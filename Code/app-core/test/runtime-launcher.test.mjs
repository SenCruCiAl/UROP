import { test } from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import fs from 'node:fs/promises';
import { once } from 'node:events';
import net from 'node:net';
import { spawn as realSpawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { RuntimeLauncher } from '../src/runtime-launcher.mjs';
import { tmpDir } from './helpers.mjs';

const FAKE = path.join(path.dirname(fileURLToPath(import.meta.url)), 'fixtures', 'fake-runtime.mjs');
const sim = { id: 'endo.molar', version: '1.0.0', packageDir: 'C:/pkg', entry: { kind: 'gltf', path: 'scene.glb' } };

function launcher(dir, mode, opts = {}) {
  const l = new RuntimeLauncher({
    runtimePath: process.execPath, runtimeArgs: [FAKE, mode], dataDir: dir,
    heartbeatTimeoutMs: 400, startupTimeoutMs: 2000, terminateGraceMs: 300, ...opts,
  });
  const events = [];
  l.on('event', (e) => events.push(e));
  return { l, events };
}

const until = (l, type) => new Promise((resolve) => { const on = (e) => { if (e.type === type) { l.off('event', on); resolve(e); } }; l.on('event', on); });

test('normal end: welcome, records, checkpoint, ended completed', async (t) => {
  const dir = await tmpDir(t);
  const { l, events } = launcher(dir, 'complete');
  const records = [];
  l.on('record', (r) => records.push(r));
  const spawned = [];
  l.spawnFn = (cmd, args, opts) => { spawned.push({ args, env: opts.env }); return realSpawn(cmd, args, opts); };
  await l.launch({ sessionId: 's1', simulation: sim });
  await once(l, 'exit');
  // token only in env, never argv
  assert.ok(!spawned[0].args.some((a) => a === spawned[0].env.SURGIFLOW_IPC_TOKEN));
  assert.match(spawned[0].env.SURGIFLOW_IPC_TOKEN, /^[0-9a-f]{64}$/);
  assert.deepEqual(events.find((e) => e.type === 'state'), { type: 'state', phase: 'running', elapsedMs: 0 });
  const ended = events.find((e) => e.type === 'ended');
  assert.equal(ended.status, 'completed');
  assert.equal(ended.summary.resumedFrom, null);
  assert.ok(!events.some((e) => e.type === 'crashed'));
  assert.deepEqual(records, [{ sessionId: 's1', t: 10, name: 'step.done', data: { step: 1 } }]);
  assert.equal(l.isActive, false);
});

test('crash mid-session -> crashed with checkpoint -> resume relaunches as a NEW session with resumeFrom', async (t) => {
  const dir = await tmpDir(t);
  const { l, events } = launcher(dir, 'crash');
  await l.launch({ sessionId: 's2', simulation: sim });
  const crashed = await until(l, 'crashed');
  assert.deepEqual(crashed, { type: 'crashed', hasCheckpoint: true });
  const saved = JSON.parse(await fs.readFile(path.join(dir, 'checkpoints', 's2.json'), 'utf8'));
  assert.deepEqual(saved.state, { step: 3 });
  assert.ok(!events.some((e) => e.type === 'ended'), 'interrupted session never marked ended/completed');

  l.runtimeArgs = [FAKE, 'complete'];
  await l.launch({ sessionId: 's3', simulation: sim, resumeFromSessionId: 's2' });
  const ended = await until(l, 'ended');
  assert.deepEqual(ended.summary.resumedFrom, { step: 3 });
  assert.equal(ended.summary.sessionId, 's3', 'welcome carries the new session id');
  await once(l, 'exit');
  // new checkpoints go under the new id; the crashed session's checkpoint is untouched
  assert.deepEqual(JSON.parse(await fs.readFile(path.join(dir, 'checkpoints', 's3.json'), 'utf8')).state, { step: 1 });
  assert.deepEqual(JSON.parse(await fs.readFile(path.join(dir, 'checkpoints', 's2.json'), 'utf8')).state, { step: 3 });
});

test('resumeFromSessionId is validated and must differ from the new session id', async (t) => {
  const dir = await tmpDir(t);
  const { l } = launcher(dir, 'complete');
  await assert.rejects(l.launch({ sessionId: 's4', simulation: sim, resumeFromSessionId: '../x' }), /invalid sessionId/);
  await assert.rejects(l.launch({ sessionId: 's4', simulation: sim, resumeFromSessionId: 's4' }), /new session/);
  assert.equal(l.isActive, false);
});

test('package cache root is passed to the runtime as -sf-package-root after -sf-ipc-port', async (t) => {
  const dir = await tmpDir(t);
  const { l } = launcher(dir, 'complete', { packageRoot: path.resolve(dir, 'cache', 'packages') });
  const spawned = [];
  l.spawnFn = (cmd, args, opts) => { spawned.push(args); return realSpawn(cmd, args, opts); };
  await l.launch({ sessionId: 's5', simulation: sim });
  await once(l, 'exit');
  const a = spawned[0];
  assert.deepEqual(a.slice(0, 2), [FAKE, 'complete']);
  assert.equal(a[2], '-sf-ipc-port');
  assert.deepEqual(a.slice(4), ['-sf-package-root', path.resolve(dir, 'cache', 'packages')]);
});

test('heartbeat loss -> process killed and crashed', async (t) => {
  const dir = await tmpDir(t);
  const { l } = launcher(dir, 'hang');
  await l.launch({ sessionId: 's3', simulation: sim });
  const crashed = await until(l, 'crashed');
  assert.equal(crashed.hasCheckpoint, false);
  assert.equal(l.isActive, false);
});

test('silence while loading is not a crash (slow PC, first start)', async (t) => {
  const dir = await tmpDir(t);
  const { l, events } = launcher(dir, 'slowload'); // silent for longer than heartbeatTimeoutMs before 'running'
  await l.launch({ sessionId: 's9', simulation: sim });
  await once(l, 'exit');
  assert.equal(events.find((e) => e.type === 'ended')?.status, 'completed');
  assert.ok(!events.some((e) => e.type === 'crashed'));
});

test('resume without checkpoint is refused', async (t) => {
  const dir = await tmpDir(t);
  const { l } = launcher(dir, 'complete');
  await assert.rejects(l.launch({ sessionId: 'nope', simulation: sim, resumeFromSessionId: 'gone' }), /no checkpoint/);
});

test('pause/resume/terminate and single active session guard', async (t) => {
  const dir = await tmpDir(t);
  const { l, events } = launcher(dir, 'interactive');
  await l.launch({ sessionId: 's4', simulation: sim });
  await until(l, 'state');
  await assert.rejects(l.launch({ sessionId: 's5', simulation: sim }), /already active/);
  const paused = until(l, 'state');
  l.pause();
  assert.equal((await paused).phase, 'paused');
  const running = until(l, 'state');
  l.resume();
  assert.equal((await running).phase, 'running');
  await l.terminate('user');
  const ended = events.find((e) => e.type === 'ended');
  assert.equal(ended.status, 'aborted');
  assert.equal(ended.summary.reason, 'user');
  assert.ok(!events.some((e) => e.type === 'crashed'));
});

test('terminate kills a runtime that ignores it, recorded as aborted', async (t) => {
  const dir = await tmpDir(t);
  const { l, events } = launcher(dir, 'stubborn', { heartbeatTimeoutMs: 5000 });
  await l.launch({ sessionId: 's6', simulation: sim });
  await until(l, 'state');
  await l.terminate('shell-exit');
  assert.deepEqual(events.at(-1).type, 'ended');
  assert.equal(events.at(-1).status, 'aborted');
});

test('wrong token from runtime -> handshake error, process killed, crashed', async (t) => {
  const dir = await tmpDir(t);
  const { l, events } = launcher(dir, 'badtoken');
  await l.launch({ sessionId: 's7', simulation: sim });
  await until(l, 'crashed');
  assert.ok(events.some((e) => e.type === 'error' && e.code === 'handshake_failed'));
});

// Security: any local process can reach the loopback port. A bad hello must cost the intruder its own socket only,
// never the real session (previously it emitted handshake_failed and killed the Unity process).
test('an intruder with a bad hello cannot end the session', { timeout: 10_000 }, async (t) => {
  const dir = await tmpDir(t);
  const { l, events } = launcher(dir, 'complete');
  l.spawnFn = (cmd, args, opts) => {
    const port = Number(args[args.indexOf('-sf-ipc-port') + 1]);
    const intruder = net.connect(port, '127.0.0.1', () =>
      intruder.write(`{"type":"hello","seq":0,"token":"${'00'.repeat(32)}","protocol":1}
`));
    intruder.on('error', () => {});
    return realSpawn(cmd, args, opts); // the real runtime starts after the intruder has connected
  };
  await l.launch({ sessionId: 's8', simulation: sim });
  const ended = await until(l, 'ended');
  assert.equal(ended.status, 'completed');
  assert.ok(!events.some((e) => e.type === 'error' && e.code === 'handshake_failed'));
  assert.ok(!events.some((e) => e.type === 'crashed'));
});
