// Shell side of the Unity runtime IPC (contracts/README.md section 1, protocol 1).
// 127.0.0.1 only, ephemeral port, NDJSON (1 MiB per line), first frame must be hello with the launch token.
import net from 'node:net';
import crypto from 'node:crypto';
import { EventEmitter } from 'node:events';

export const PROTOCOL = 1;
export const MAX_LINE_BYTES = 1024 * 1024;
export const HELLO_TIMEOUT_MS = 10_000;

export function newToken() {
  return crypto.randomBytes(32).toString('hex');
}

// Hash both sides first so timingSafeEqual always gets equal-length buffers (no length leak, no throw).
export function tokensEqual(expected, given) {
  if (typeof given !== 'string') return false;
  const a = crypto.createHash('sha256').update(expected, 'utf8').digest();
  const b = crypto.createHash('sha256').update(given, 'utf8').digest();
  return crypto.timingSafeEqual(a, b);
}

// Splits a byte stream into JSON objects, one per line. Calls onError once and stops on any violation.
export function createLineParser(onFrame, onError, maxLine = MAX_LINE_BYTES) {
  let chunks = [];
  let pending = 0;
  let dead = false;
  const fail = (err) => { dead = true; chunks = []; onError(err); };
  return (data) => {
    if (dead) return;
    let start = 0;
    while (!dead) {
      const nl = data.indexOf(0x0a, start);
      if (nl === -1) break;
      const part = data.subarray(start, nl);
      if (pending + part.length > maxLine) return fail(new Error('line exceeds 1 MiB'));
      const line = Buffer.concat([...chunks, part]).toString('utf8').replace(/\r$/, '');
      chunks = []; pending = 0; start = nl + 1;
      if (line.trim() === '') continue;
      let obj;
      try { obj = JSON.parse(line); } catch { return fail(new Error('invalid JSON frame')); }
      if (!obj || typeof obj !== 'object' || Array.isArray(obj) || typeof obj.type !== 'string' || !Number.isInteger(obj.seq)) {
        return fail(new Error('frame must be an object with string type and integer seq'));
      }
      onFrame(obj);
    }
    if (dead) return;
    const rest = data.subarray(start);
    if (pending + rest.length > maxLine) return fail(new Error('line exceeds 1 MiB'));
    if (rest.length) { chunks.push(rest); pending += rest.length; }
  };
}

// One authenticated runtime connection. Emits 'frame' (obj), 'close' (reason).
export class IpcConnection extends EventEmitter {
  constructor(socket) {
    super();
    this.socket = socket;
    this.sendSeq = 0;
    this.lastRecvSeq = -1;
    this.closed = false;
  }

  send(type, fields = {}) {
    if (this.closed) return false;
    const line = JSON.stringify({ ...fields, type, seq: this.sendSeq++ }) + '\n';
    this.socket.write(line);
    return true;
  }

  close(reason = 'closed') {
    if (this.closed) return;
    this.closed = true;
    this.socket.destroy();
    this.emit('close', reason);
  }
}

/**
 * Starts the IPC server. Resolves once listening; `server.port` is the ephemeral port.
 * Events: 'connection' (IpcConnection, helloFrame) after a valid hello; 'rejected' (reason) for any refused peer.
 * Only one authenticated connection is accepted per server (one server per launch).
 */
export function createIpcServer({ token, helloTimeoutMs = HELLO_TIMEOUT_MS, maxLine = MAX_LINE_BYTES } = {}) {
  if (typeof token !== 'string' || token.length === 0) throw new Error('token required');
  const emitter = new EventEmitter();
  let authed = null;

  const server = net.createServer((socket) => {
    // Defence in depth: we only listen on loopback, but re-check the peer.
    const remote = socket.remoteAddress;
    if (remote !== '127.0.0.1' && remote !== '::ffff:127.0.0.1') {
      socket.destroy();
      emitter.emit('rejected', 'non-loopback peer');
      return;
    }
    if (authed) {
      socket.destroy();
      emitter.emit('rejected', 'already connected');
      return;
    }
    let conn = null;
    const reject = (reason) => {
      clearTimeout(timer);
      if (conn) return conn.close(reason);
      socket.destroy();
      emitter.emit('rejected', reason);
    };
    const timer = setTimeout(() => reject('no hello within timeout'), helloTimeoutMs);

    const onFrame = (frame) => {
      if (!conn) {
        if (frame.type !== 'hello') return reject('first frame was not hello');
        if (!tokensEqual(token, frame.token)) return reject('bad token');
        if (frame.protocol !== PROTOCOL) return reject(`unsupported protocol ${frame.protocol}`);
        if (authed) return reject('already connected');
        clearTimeout(timer);
        conn = new IpcConnection(socket);
        conn.lastRecvSeq = frame.seq;
        authed = conn;
        emitter.emit('connection', conn, frame);
        return;
      }
      if (frame.seq <= conn.lastRecvSeq) return conn.close(`non-monotonic seq ${frame.seq}`);
      conn.lastRecvSeq = frame.seq;
      conn.emit('frame', frame);
    };
    const parse = createLineParser(onFrame, (err) => reject(err.message), maxLine);

    socket.on('data', parse);
    socket.on('error', () => {});
    socket.on('close', () => {
      clearTimeout(timer);
      if (conn && !conn.closed) { conn.closed = true; conn.emit('close', 'peer closed'); }
    });
  });

  emitter.server = server;
  emitter.close = () => new Promise((resolve) => {
    if (authed) authed.close('server closing');
    server.close(() => resolve());
  });

  return new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', () => {
      emitter.port = server.address().port;
      resolve(emitter);
    });
  });
}
