// Offline-first outbox for session records. Records are appended to <dir>/<sessionId>.jsonl (never rewritten);
// upload progress lives in <dir>/<sessionId>.ack.json. Flush POSTs to the backend:
//   POST /sessions/{id}/events {events:[{seq,t,name,data}]}   (backend is idempotent by seq)
//   POST /sessions/{id}/end    {status, summary}
// seq is assigned here (per session, persisted), not taken from Unity frames, because a resumed runtime restarts its own seq.
import fs from 'node:fs/promises';
import path from 'node:path';
import { writeFileAtomic, readJsonOrNull } from './atomic.mjs';

const SESSION_ID_RE = /^[A-Za-z0-9_-]{1,128}$/;
const END_STATUSES = new Set(['completed', 'aborted', 'interrupted']);
const BATCH = 500;

export class SessionSync {
  constructor({ dir, baseUrl, fetch = globalThis.fetch, getHeaders = () => ({}), backoffBaseMs = 1000, backoffMaxMs = 5 * 60_000 }) {
    Object.assign(this, { dir, baseUrl: baseUrl.replace(/\/$/, ''), fetchFn: fetch, getHeaders, backoffBaseMs, backoffMaxMs });
    this.nextSeq = new Map();
    this.chain = Promise.resolve(); // serialises appends and flushes
    this.failures = 0;
    this.timer = null;
    this.stopped = true;
  }

  _file(id, ext) {
    if (!SESSION_ID_RE.test(id)) throw new Error('invalid sessionId');
    return path.join(this.dir, `${id}.${ext}`);
  }

  _serial(fn) {
    const p = this.chain.then(fn);
    this.chain = p.catch(() => {});
    return p;
  }

  async _readRecords(id) {
    let text = '';
    try { text = await fs.readFile(this._file(id, 'jsonl'), 'utf8'); } catch (err) { if (err.code !== 'ENOENT') throw err; }
    const out = [];
    for (const line of text.split('\n')) {
      if (!line.trim()) continue;
      try { out.push(JSON.parse(line)); } catch { /* torn last line after a crash: skip */ }
    }
    return out;
  }

  async _append(id, rec) {
    await fs.mkdir(this.dir, { recursive: true });
    await fs.appendFile(this._file(id, 'jsonl'), JSON.stringify(rec) + '\n');
  }

  /** Append a procedure event. Returns the assigned seq. */
  recordEvent(sessionId, { t, name, data = {} }) {
    return this._serial(async () => {
      if (!this.nextSeq.has(sessionId)) {
        const recs = await this._readRecords(sessionId);
        this.nextSeq.set(sessionId, recs.reduce((m, r) => (r.kind === 'event' ? Math.max(m, r.seq + 1) : m), 0));
      }
      const seq = this.nextSeq.get(sessionId);
      this.nextSeq.set(sessionId, seq + 1);
      await this._append(sessionId, { kind: 'event', seq, t, name, data });
      return seq;
    });
  }

  recordEnd(sessionId, { status, summary = {} }) {
    if (!END_STATUSES.has(status)) throw new Error(`invalid end status ${status}`);
    return this._serial(() => this._append(sessionId, { kind: 'end', status, summary }));
  }

  async _post(url, body) {
    const res = await this.fetchFn(url, {
      method: 'POST',
      headers: { 'content-type': 'application/json', ...(await this.getHeaders()) },
      body: JSON.stringify(body),
    });
    if (!res.ok) throw Object.assign(new Error(`HTTP ${res.status} for ${url}`), { status: res.status });
  }

  /** Send everything pending. Throws on the first failure (progress already acked is kept). */
  flush() {
    return this._serial(async () => {
      let names = [];
      try { names = await fs.readdir(this.dir); } catch { return { sent: 0 }; }
      let sent = 0;
      for (const n of names) {
        if (!n.endsWith('.jsonl')) continue;
        const id = n.slice(0, -'.jsonl'.length);
        if (!SESSION_ID_RE.test(id)) continue;
        sent += await this._flushSession(id);
      }
      return { sent };
    });
  }

  async _flushSession(id) {
    const ackFile = this._file(id, 'ack.json');
    const ack = (await readJsonOrNull(ackFile)) ?? { ackedSeq: -1, endSent: false };
    if (ack.endSent || ack.rejected) return 0;
    try {
      return await this._sendSession(id, ack, ackFile);
    } catch (err) {
      // Permanent rejection: park the session (data stays on disk for review) so it can't block the others.
      if (err.status >= 400 && err.status < 500 && ![401, 408, 429].includes(err.status)) {
        ack.rejected = { status: err.status, at: new Date().toISOString() };
        await writeFileAtomic(ackFile, JSON.stringify(ack));
        return 0;
      }
      throw err;
    }
  }

  async _sendSession(id, ack, ackFile) {
    const recs = await this._readRecords(id);
    const seen = new Set();
    const events = recs.filter((r) => r.kind === 'event' && r.seq > ack.ackedSeq && !seen.has(r.seq) && seen.add(r.seq))
      .sort((a, b) => a.seq - b.seq);
    let sent = 0;
    for (let i = 0; i < events.length; i += BATCH) {
      const batch = events.slice(i, i + BATCH).map(({ seq, t, name, data }) => ({ seq, t, name, data }));
      await this._post(`${this.baseUrl}/sessions/${id}/events`, { events: batch });
      ack.ackedSeq = batch[batch.length - 1].seq;
      await writeFileAtomic(ackFile, JSON.stringify(ack));
      sent += batch.length;
    }
    const end = recs.find((r) => r.kind === 'end'); // first end record wins
    if (end) {
      await this._post(`${this.baseUrl}/sessions/${id}/end`, { status: end.status, summary: end.summary });
      ack.endSent = true;
      await writeFileAtomic(ackFile, JSON.stringify(ack));
      sent += 1;
    }
    return sent;
  }

  nextDelayMs() {
    return Math.min(this.backoffMaxMs, this.backoffBaseMs * 2 ** Math.max(0, this.failures - 1));
  }

  /**
   * Background loop: flush every intervalMs; on failure retry with exponential backoff.
   * Transient errors (network, 5xx, 401/408/429) are retried; other 4xx park the session as ack.rejected.
   */
  start(intervalMs = 30_000) {
    this.stopped = false;
    const tick = async () => {
      if (this.stopped) return;
      let delay = intervalMs;
      try {
        await this.flush();
        this.failures = 0;
      } catch {
        this.failures++;
        delay = this.nextDelayMs();
      }
      if (!this.stopped) this.timer = setTimeout(tick, delay);
    };
    this.timer = setTimeout(tick, 0);
  }

  stop() {
    this.stopped = true;
    clearTimeout(this.timer);
  }
}
