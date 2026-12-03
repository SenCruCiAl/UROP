import { test } from 'node:test';
import assert from 'node:assert/strict';
import net from 'node:net';
import { once } from 'node:events';
import { createIpcServer, newToken, tokensEqual, createLineParser } from '../src/ipc-server.mjs';

async function setup(t, opts = {}) {
  const token = newToken();
  const srv = await createIpcServer({ token, ...opts });
  t.after(() => srv.close());
  const sock = net.connect(srv.port, '127.0.0.1');
  await once(sock, 'connect');
  t.after(() => sock.destroy());
  return { token, srv, sock };
}

const line = (o) => JSON.stringify(o) + '\n';

test('token compare is constant-time and length-safe', () => {
  const tok = newToken();
  assert.equal(tok.length, 64);
  assert.ok(tokensEqual(tok, tok));
  assert.ok(!tokensEqual(tok, tok.slice(1)));
  assert.ok(!tokensEqual(tok, undefined));
});

test('good token: connection accepted, frames flow with seq', async (t) => {
  const { token, srv, sock } = await setup(t);
  const conn = once(srv, 'connection');
  sock.write(line({ type: 'hello', seq: 0, token, protocol: 1, runtimeVersion: '1.0.0' }));
  const [c, hello] = await conn;
  assert.equal(hello.runtimeVersion, '1.0.0');
  const gotFrame = once(c, 'frame');
  sock.write(line({ type: 'heartbeat', seq: 1 }));
  assert.equal((await gotFrame)[0].type, 'heartbeat');
  c.send('ping'); c.send('ping');
  let data = '';
  while (data.split('\n').length < 3) data += (await once(sock, 'data'))[0];
  const frames = data.trim().split('\n').map((l) => JSON.parse(l));
  assert.deepEqual(frames.map((f) => f.seq), [0, 1]);
});

test('bad token rejected and socket closed', async (t) => {
  const { srv, sock } = await setup(t);
  const rej = once(srv, 'rejected');
  sock.write(line({ type: 'hello', seq: 0, token: newToken(), protocol: 1 }));
  assert.equal((await rej)[0], 'bad token');
  await once(sock, 'close');
});

test('wrong first frame rejected', async (t) => {
  const { token, srv, sock } = await setup(t);
  const rej = once(srv, 'rejected');
  sock.write(line({ type: 'heartbeat', seq: 0, token }));
  assert.equal((await rej)[0], 'first frame was not hello');
});

test('no hello within timeout rejected', async (t) => {
  const { srv } = await setup(t, { helloTimeoutMs: 50 });
  assert.equal((await once(srv, 'rejected'))[0], 'no hello within timeout');
});

test('oversize line rejected even without newline', async (t) => {
  const { srv, sock } = await setup(t);
  const rej = once(srv, 'rejected');
  sock.write('{"type":"hello","x":"' + 'a'.repeat(1024 * 1024 + 10));
  assert.match((await rej)[0], /1 MiB/);
});

test('non-monotonic seq closes an authenticated connection', async (t) => {
  const { token, srv, sock } = await setup(t);
  const conn = once(srv, 'connection');
  sock.write(line({ type: 'hello', seq: 5, token, protocol: 1 }));
  const [c] = await conn;
  const closed = once(c, 'close');
  sock.write(line({ type: 'heartbeat', seq: 5 }));
  assert.match((await closed)[0], /non-monotonic/);
});

test('line parser handles split chunks and CRLF', () => {
  const got = [];
  const p = createLineParser((f) => got.push(f), (e) => { throw e; });
  p(Buffer.from('{"type":"a","se'));
  p(Buffer.from('q":0}\r\n{"type":"b","seq":1}\n'));
  assert.deepEqual(got.map((f) => f.type), ['a', 'b']);
});
