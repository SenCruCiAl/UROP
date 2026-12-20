// Launches the Unity player for one session and supervises it (contracts/README.md section 1 + crash rules).
// Emits 'event' with the bridge session.onEvent shapes:
//   {type:'state',phase,elapsedMs} | {type:'ended',status,summary} | {type:'crashed',hasCheckpoint} | {type:'error',code,message}
// Also emits 'record' ({sessionId, t, name, data}) for procedure events, for the session-sync outbox.
import { spawn as nodeSpawn } from 'node:child_process';
import { EventEmitter } from 'node:events';
import path from 'node:path';
import { createIpcServer, newToken } from './ipc-server.mjs';
import { writeFileAtomic, readJsonOrNull } from './atomic.mjs';

const SESSION_ID_RE = /^[A-Za-z0-9_-]{1,128}$/;

export class RuntimeLauncher extends EventEmitter {
  /**
   * @param {object} o
   * @param {string} o.runtimePath Unity player executable
   * @param {string[]} [o.runtimeArgs] extra args placed before -sf-ipc-port (tests use this for the fake runtime script)
   * @param {string} o.dataDir where checkpoints are persisted
   * @param {string} [o.packageRoot] absolute package cache root, passed as -sf-package-root so Unity refuses a packageDir outside it
   * @param {object} [o.settings] {quality, locale, reducedMotion} passed in welcome
   * @param {number} [o.startupTimeoutMs] limit for the hello, and for silence while loading: a cold first start on a slow PC takes well over 10 s
   */
  constructor({
    runtimePath, runtimeArgs = [], dataDir, packageRoot, settings = { quality: 'high', locale: 'en', reducedMotion: false },
    heartbeatTimeoutMs = 5000, startupTimeoutMs = 60_000, terminateGraceMs = 5000, spawn = nodeSpawn,
  }) {
    super();
    if (!runtimePath) throw new Error('runtimePath required');
    if (!dataDir) throw new Error('dataDir required');
    Object.assign(this, { runtimePath, runtimeArgs, dataDir, packageRoot, settings, heartbeatTimeoutMs, startupTimeoutMs, terminateGraceMs, spawnFn: spawn });
    this.active = null;
  }

  checkpointPath(sessionId) {
    if (!SESSION_ID_RE.test(sessionId)) throw new Error('invalid sessionId');
    return path.join(this.dataDir, 'checkpoints', `${sessionId}.json`);
  }

  async loadCheckpoint(sessionId) {
    const rec = await readJsonOrNull(this.checkpointPath(sessionId));
    return rec ? rec.state : null;
  }

  async hasCheckpoint(sessionId) {
    return (await this.loadCheckpoint(sessionId)) != null;
  }

  get isActive() { return this.active != null; }

  /**
   * @param {{sessionId:string, simulation:{id:string,version:string,packageDir:string,entry:object}, resumeFromSessionId?:string}} a
   * Crash recovery runs as a NEW session (sessionId) seeded with the checkpoint of the crashed one (resumeFromSessionId).
   * Resolves once the process is spawned and listening; outcome arrives via 'event'.
   */
  async launch({ sessionId, simulation, resumeFromSessionId }) {
    if (this.active) throw new Error('a session is already active');
    this.checkpointPath(sessionId); // validates id
    let resumeFrom = null;
    if (resumeFromSessionId != null) {
      // the crashed session stays interrupted forever: its id is never reused for the resumed run
      if (resumeFromSessionId === sessionId) throw new Error('resume must run as a new session');
      resumeFrom = await this.loadCheckpoint(resumeFromSessionId); // validates id
      if (resumeFrom == null) throw new Error('no checkpoint to resume from');
    }

    const s = { sessionId, simulation, resumeFrom, ended: false, crashed: false, terminating: null, conn: null, running: false, child: null, hbTimer: null, server: null, finished: false, checkpointWrite: Promise.resolve() };
    this.active = s;
    try {
      const token = newToken();
      s.server = await createIpcServer({ token });
      // A refused peer (bad token, wrong first frame) only loses its own socket: any local process can connect,
      // so it must not be able to end the session. The launch fails only if no valid hello arrives in time.
      s.server.on('rejected', () => {});
      s.connectTimer = setTimeout(() => {
        if (s.conn || s.finished) return;
        s.handshakeReported = true;
        this._emit({ type: 'error', code: 'handshake_failed', message: 'runtime did not complete the handshake in time' });
        this._kill(s);
      }, this.startupTimeoutMs);
      s.server.on('connection', (conn, hello) => this._onConnection(s, conn, hello));

      const args = [...this.runtimeArgs, '-sf-ipc-port', String(s.server.port)];
      if (this.packageRoot) args.push('-sf-package-root', this.packageRoot);
      // Token goes only in the child's environment: never argv, never logged.
      s.child = this.spawnFn(this.runtimePath, args, {
        env: { ...process.env, SURGIFLOW_IPC_TOKEN: token },
        stdio: 'ignore',
        windowsHide: false,
      });
      s.child.on('error', (err) => {
        s.spawnFailed = true;
        this._emit({ type: 'error', code: 'spawn_failed', message: err.message });
        this._finish(s, null);
      });
      s.child.on('exit', (code) => this._finish(s, code));
    } catch (err) {
      if (s.server) await s.server.close();
      this.active = null;
      throw err;
    }
  }

  _emit(e) { this.emit('event', e); }

  _onConnection(s, conn, hello) {
    clearTimeout(s.connectTimer);
    s.conn = conn;
    s.runtimeVersion = hello.runtimeVersion;
    this._armHeartbeat(s);
    conn.send('welcome', {
      sessionId: s.sessionId,
      simulation: {
        id: s.simulation.id, version: s.simulation.version,
        packageDir: s.simulation.packageDir, entry: s.simulation.entry,
      },
      resumeFrom: s.resumeFrom,
      settings: this.settings,
    });
    conn.on('frame', (f) => this._onFrame(s, f));
    conn.on('close', () => { if (!s.ended && !s.terminating) this._kill(s); });
  }

  _armHeartbeat(s) {
    clearTimeout(s.hbTimer);
    s.hbTimer = setTimeout(() => {
      if (s.ended || s.finished) return;
      s.crashed = true; // heartbeat loss counts as a crash even if the process is still alive
      this._kill(s);
    }, s.running ? this.heartbeatTimeoutMs : this.startupTimeoutMs); // loading blocks Unity's main thread, which sends the heartbeats
  }

  _onFrame(s, f) {
    switch (f.type) {
      case 'heartbeat': this._armHeartbeat(s); break;
      case 'ready': break;
      case 'state':
        if (f.phase === 'running' && !s.running) { s.running = true; this._armHeartbeat(s); }
        this._emit({ type: 'state', phase: f.phase, elapsedMs: f.elapsedMs });
        break;
      case 'event':
        this.emit('record', { sessionId: s.sessionId, t: f.t, name: f.name, data: f.data ?? {} });
        break;
      case 'checkpoint':
        if (f.state && typeof f.state === 'object') {
          const rec = JSON.stringify({ sessionId: s.sessionId, savedAt: new Date().toISOString(), state: f.state });
          s.checkpointWrite = s.checkpointWrite.then(() => writeFileAtomic(this.checkpointPath(s.sessionId), rec))
            .catch((err) => this._emit({ type: 'error', code: 'checkpoint_write_failed', message: err.message }));
        }
        break;
      case 'ended':
        if (f.status !== 'completed' && f.status !== 'aborted') break;
        s.ended = true;
        clearTimeout(s.hbTimer);
        this._emit({ type: 'ended', status: f.status, summary: f.summary ?? {} });
        break;
      case 'error':
        this._emit({ type: 'error', code: String(f.code), message: String(f.message) });
        if (f.fatal) this._kill(s);
        break;
      default: break; // unknown frames are ignored for forward compatibility
    }
  }

  _kill(s) {
    if (s.child && s.child.exitCode === null && !s.child.killed) s.child.kill();
  }

  async _finish(s, code) {
    if (s.finished) return;
    s.finished = true;
    clearTimeout(s.hbTimer);
    clearTimeout(s.killTimer);
    clearTimeout(s.connectTimer);
    await s.checkpointWrite;
    await s.server?.close();
    if (this.active === s) this.active = null;
    if (s.ended) return this.emit('exit', code);
    if (s.terminating && !s.crashed) {
      // User/shell asked to stop and the runtime died without an 'ended': record as aborted, never completed.
      this._emit({ type: 'ended', status: 'aborted', summary: { reason: s.terminating, runtimeExit: code } });
    } else {
      if (!s.conn && !s.handshakeReported && !s.spawnFailed) {
        this._emit({ type: 'error', code: 'handshake_failed', message: 'runtime exited before completing the handshake' });
      }
      this._emit({ type: 'crashed', hasCheckpoint: await this.hasCheckpoint(s.sessionId) });
    }
    this.emit('exit', code);
  }

  pause() { return this._send('pause'); }
  resume() { return this._send('resume'); }

  _send(type, fields) {
    const s = this.active;
    if (!s?.conn) throw new Error('no connected session');
    s.conn.send(type, fields);
  }

  /** Graceful terminate, then kill after terminateGraceMs. Resolves when the process has exited. */
  terminate(reason = 'user') {
    const s = this.active;
    if (!s) return Promise.resolve();
    const exited = new Promise((resolve) => this.once('exit', resolve));
    if (!s.terminating) {
      s.terminating = reason;
      if (s.conn && !s.conn.closed) s.conn.send('terminate', { reason });
      else this._kill(s);
      s.killTimer = setTimeout(() => this._kill(s), this.terminateGraceMs);
    }
    return exited.then(() => undefined);
  }
}
