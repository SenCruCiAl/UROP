// Background package installer: fetch signed manifest, download only missing objects (resumable via HTTP Range),
// verify sha256, then install atomically through PackageCache.
// Emits 'progress' with the bridge packages.onProgress shape:
//   {jobId, id, version, bytesDone, bytesTotal, state: 'queued'|'downloading'|'verifying'|'installed'|'failed', error?}
import fs from 'node:fs/promises';
import { createWriteStream } from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { EventEmitter } from 'node:events';
import { Readable } from 'node:stream';
import { pipeline } from 'node:stream/promises';

export class Downloader extends EventEmitter {
  /**
   * @param {object} o
   * @param {import('./package-cache.mjs').PackageCache} o.cache
   * @param {string} o.baseUrl backend API base, e.g. https://api.example/api/v1
   * @param {() => Promise<object>|object} [o.getHeaders] auth headers per request
   */
  constructor({ cache, baseUrl, concurrency = 2, fetch = globalThis.fetch, getHeaders = () => ({}) }) {
    super();
    Object.assign(this, { cache, baseUrl: baseUrl.replace(/\/$/, ''), concurrency, fetchFn: fetch, getHeaders });
    this.jobs = new Map();
    this.queue = [];
    this.running = 0;
  }

  /** Queue an install; returns the jobId immediately. A second request for the same id@version reuses the live job. */
  install(id, version) {
    this.cache.versionDir(id, version); // throws on an invalid id/version before it reaches a URL
    for (const j of this.jobs.values()) {
      if (j.id === id && j.version === version && !j.done) return j.jobId;
    }
    const job = { jobId: crypto.randomUUID(), id, version, bytesDone: 0, bytesTotal: 0, state: 'queued', done: false, abort: new AbortController() };
    this.jobs.set(job.jobId, job);
    this.queue.push(job);
    this._report(job);
    this._pump();
    return job.jobId;
  }

  cancel(jobId) {
    const job = this.jobs.get(jobId);
    if (!job || job.done) return;
    job.abort.abort();
    const i = this.queue.indexOf(job);
    if (i !== -1) { this.queue.splice(i, 1); this._fail(job, 'cancelled'); }
  }

  /** Resolves when the job finishes (installed or failed). */
  wait(jobId) {
    const job = this.jobs.get(jobId);
    if (!job) return Promise.reject(new Error('unknown job'));
    if (job.done) return Promise.resolve(job.state);
    return new Promise((resolve) => {
      const on = (p) => { if (p.jobId === jobId && (p.state === 'installed' || p.state === 'failed')) { this.off('progress', on); resolve(p.state); } };
      this.on('progress', on);
    });
  }

  _report(job, error) {
    const p = { jobId: job.jobId, id: job.id, version: job.version, bytesDone: job.bytesDone, bytesTotal: job.bytesTotal, state: job.state };
    if (error) p.error = error;
    this.emit('progress', p);
  }

  _fail(job, error) {
    job.state = 'failed';
    job.done = true;
    this._report(job, error);
  }

  _pump() {
    while (this.running < this.concurrency && this.queue.length) {
      const job = this.queue.shift();
      this.running++;
      this._run(job)
        .catch((err) => this._fail(job, job.abort.signal.aborted ? 'cancelled' : err.message))
        .finally(() => { this.running--; this._pump(); });
    }
  }

  async _get(url, signal, extraHeaders = {}) {
    const headers = { ...(await this.getHeaders()), ...extraHeaders };
    return this.fetchFn(url, { headers, signal });
  }

  async _run(job) {
    const { signal } = job.abort;
    const base = `${this.baseUrl}/packages/${encodeURIComponent(job.id)}/${encodeURIComponent(job.version)}`;
    const mRes = await this._get(`${base}/manifest`, signal);
    if (!mRes.ok) throw new Error(`manifest HTTP ${mRes.status}`);
    const manifestBytes = Buffer.from(await mRes.arrayBuffer());
    const sRes = await this._get(`${base}/manifest.sig`, signal);
    if (!sRes.ok) throw new Error(`manifest.sig HTTP ${sRes.status}`);
    const sig = (await sRes.text()).trim();

    const manifest = this.cache.parseManifest(manifestBytes, sig); // reject before downloading anything
    // A validly signed manifest for another id/version (e.g. an older one) must not be installed in its place.
    if (manifest.id !== job.id || manifest.version !== job.version) throw new Error('manifest does not match the requested package');
    const plan = await this.cache.plan(manifest);
    job.bytesTotal = plan.missingBytes;
    job.state = 'downloading';
    this._report(job);

    for (const obj of plan.missing) {
      await this._downloadObject(job, obj, signal);
    }
    job.state = 'verifying';
    this._report(job);
    await this.cache.install(manifestBytes, sig);
    job.state = 'installed';
    job.done = true;
    this._report(job);
  }

  async _downloadObject(job, { sha256, size }, signal) {
    const dest = this.cache.objectPath(sha256);
    const part = `${dest}.part`;
    await fs.mkdir(path.dirname(dest), { recursive: true });
    let have = 0;
    try { have = (await fs.stat(part)).size; } catch { /* no partial */ }
    if (have > size) { await fs.truncate(part, 0); have = 0; }

    const startDone = job.bytesDone;
    if (have < size) {
      const res = await this._get(`${this.baseUrl}/packages/objects/${sha256}`, signal, have ? { Range: `bytes=${have}-` } : {});
      let append = false;
      if (res.status === 206) {
        const m = /^bytes (\d+)-/.exec(res.headers.get('content-range') ?? '');
        if (!m || Number(m[1]) !== have) throw new Error(`unexpected Content-Range for ${sha256}`);
        append = true;
      } else if (res.status === 416 && have === size) {
        // already complete
      } else if (!res.ok) {
        throw new Error(`object ${sha256} HTTP ${res.status}`);
      }
      if (res.ok) {
        if (!append) have = 0; // server ignored Range: start over
        job.bytesDone = startDone + have;
        const body = Readable.fromWeb(res.body);
        let written = have;
        body.on('data', (c) => {
          written += c.length;
          if (written > size) body.destroy(new Error(`object ${sha256} is larger than the manifest says`)); // no disk fill
          job.bytesDone += c.length;
          this._report(job);
        });
        await pipeline(body, createWriteStream(part, { flags: append ? 'a' : 'w' }), { signal });
      }
    }
    try {
      await this.cache.addObject(part, sha256, size);
    } catch (err) {
      await fs.rm(part, { force: true }); // corrupt partial must not be resumed
      throw err;
    }
    job.bytesDone = startDone + size;
    this._report(job);
  }
}
