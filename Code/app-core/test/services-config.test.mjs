// E2E run: config.runtimeArgs (node.exe + fake runtime) must reach the launcher; before the fix it was dropped.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createServices } from '../src/services.mjs';
import { fileURLToPath } from 'node:url';
import { tmpDir, keys, makePackage, putObjects } from './helpers.mjs';

test('runtimeArgs from the shell config reach the runtime launcher (default: none)', async (t) => {
  const base = { appVersion: '0.1.0', apiBaseUrl: 'http://127.0.0.1:9/api/v1', publicKeyPem: keys().publicPem, runtimePath: process.execPath };
  const withArgs = createServices({ ...base, dataDir: await tmpDir(t), runtimeArgs: ['fake-runtime.mjs', 'complete'] });
  const without = createServices({ ...base, dataDir: await tmpDir(t) });
  t.after(() => Promise.all([withArgs.stop(), without.stop()]));
  assert.deepEqual(withArgs.launcher.runtimeArgs, ['fake-runtime.mjs', 'complete']);
  assert.deepEqual(without.launcher.runtimeArgs, []);
});

// E2E run: events recorded by the runtime were dropped (409) because the UI ended the session before the 30 s
// outbox flush. The 'ended' event must reach the UI only after events + end were uploaded.
test('ended reaches the UI only after the outbox (events + end) was flushed', async (t) => {
  const k = keys();
  const calls = [];
  const fetch = async (url) => { calls.push(String(url)); return { ok: true, status: 200, json: async () => ({}), text: async () => '' }; };
  const svc = createServices({
    appVersion: '0.1.0', dataDir: await tmpDir(t), apiBaseUrl: 'http://127.0.0.1:9/api/v1', publicKeyPem: k.publicPem, fetch,
    runtimePath: process.execPath, runtimeArgs: [fileURLToPath(new URL('./fixtures/fake-runtime.mjs', import.meta.url)), 'complete'],
  });
  t.after(() => svc.stop());
  const pkg = makePackage(k.privateKey, { 'scene.glb': 'glb-bytes' });
  await putObjects(svc.cache, pkg.files);
  await svc.cache.install(pkg.bytes, pkg.sig);
  await svc.bridge.auth.setSession({ accessToken: 'tok', expiresAt: new Date(Date.now() + 3600_000).toISOString() });

  const sid = '11111111-2222-4333-8444-555555555555';
  const ended = new Promise((resolve) => svc.events.on('session', (e) => { if (e.type === 'ended') resolve([...calls]); }));
  await svc.bridge.session.launch({ sessionId: sid, simulationId: 'endo.molar', version: '1.0.0' });
  const sentBeforeEnded = await ended;
  assert.deepEqual(sentBeforeEnded.filter((u) => u.includes(sid)).map((u) => u.split(sid)[1]), ['/events', '/end']);
});

// APP-1: crash-resume must create a NEW linked session. The crashed session is recorded interrupted by the shell
// and never receives 'completed'; the resumed run records its events/end under the new id and gets the old checkpoint.
test('crash -> old session interrupted; resume runs under the new session id with the old checkpoint', async (t) => {
  const k = keys();
  const calls = [];
  const fetch = async (url, init) => { calls.push({ url: String(url), body: JSON.parse(init.body) }); return { ok: true, status: 200 }; };
  const fake = fileURLToPath(new URL('./fixtures/fake-runtime.mjs', import.meta.url));
  const svc = createServices({
    appVersion: '0.1.0', dataDir: await tmpDir(t), apiBaseUrl: 'http://127.0.0.1:9/api/v1', publicKeyPem: k.publicPem, fetch,
    runtimePath: process.execPath, runtimeArgs: [fake, 'crash'],
  });
  t.after(() => svc.stop());
  const pkg = makePackage(k.privateKey, { 'scene.glb': 'glb-bytes' });
  await putObjects(svc.cache, pkg.files);
  await svc.cache.install(pkg.bytes, pkg.sig);
  const next = (type) => new Promise((resolve) => { const on = (e) => { if (e.type === type) { svc.events.off('session', on); resolve(e); } }; svc.events.on('session', on); });

  const oldId = 'aaaaaaaa-0000-4000-8000-000000000001';
  const newId = 'aaaaaaaa-0000-4000-8000-000000000002';
  const crashed = next('crashed');
  await svc.bridge.session.launch({ sessionId: oldId, simulationId: 'endo.molar', version: '1.0.0' });
  assert.deepEqual(await crashed, { type: 'crashed', hasCheckpoint: true });
  assert.deepEqual(calls.filter((c) => c.url.includes(oldId)).map((c) => [c.url.split(oldId)[1], c.body.status]), [['/end', 'interrupted']]);

  svc.launcher.runtimeArgs = [fake, 'complete'];
  const ended = next('ended');
  await svc.bridge.session.launch({ sessionId: newId, simulationId: 'endo.molar', version: '1.0.0', resumeFromSessionId: oldId });
  const e = await ended;
  assert.deepEqual(e.summary.resumedFrom, { step: 3 });
  assert.equal(e.summary.sessionId, newId);
  assert.deepEqual(calls.filter((c) => c.url.includes(newId)).map((c) => c.url.split(newId)[1]), ['/events', '/end']);
  assert.ok(!calls.some((c) => c.url.includes(oldId) && c.body.status === 'completed'), 'old session never completed');
  assert.ok(svc.launcher.packageRoot && svc.launcher.packageRoot.endsWith('packages'));
});
