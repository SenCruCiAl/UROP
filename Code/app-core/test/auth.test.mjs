// BUG-001: the web UI hands its login session to the local services; downloads and session sync send it.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createServices } from '../src/services.mjs';
import { tmpDir, keys } from './helpers.mjs';

function setup(t, dataDir, status = () => 200) {
  const calls = [];
  const fetch = async (url, init = {}) => {
    calls.push({ url, auth: init.headers?.Authorization });
    const s = status(url);
    return { ok: s < 300, status: s, arrayBuffer: async () => new ArrayBuffer(0), text: async () => '' };
  };
  const svc = createServices({ appVersion: '0.1.0', dataDir, apiBaseUrl: 'http://127.0.0.1:9/api/v1', publicKeyPem: keys().publicPem, runtimePath: 'none.exe', fetch });
  t.after(() => svc.stop());
  return { svc, calls };
}

const inAnHour = () => new Date(Date.now() + 3600_000).toISOString();

test('setSession adds the bearer header to downloads and session sync; clear removes it', async (t) => {
  const { svc, calls } = setup(t, await tmpDir(t), () => 404);
  const { bridge, downloader, sync } = svc;
  await bridge.auth.setSession({ accessToken: 'tok-1', expiresAt: inAnHour() });

  await downloader.wait(downloader.install('endo.molar', '1.0.0'));
  assert.equal(calls.at(-1).auth, 'Bearer tok-1');
  await sync.recordEvent('s1', { t: 1, name: 'a' });
  await sync.flush().catch(() => {});
  assert.ok(calls.at(-1).url.endsWith('/sessions/s1/events'));
  assert.equal(calls.at(-1).auth, 'Bearer tok-1');

  await bridge.auth.clear();
  await downloader.wait(downloader.install('endo.molar', '1.0.0'));
  assert.equal(calls.at(-1).auth, undefined);
});

test('an expired session sends no header; bad input is rejected', async (t) => {
  const { svc, calls } = setup(t, await tmpDir(t), () => 404);
  await svc.bridge.auth.setSession({ accessToken: 'old', expiresAt: new Date(Date.now() - 1000).toISOString() });
  await svc.downloader.wait(svc.downloader.install('endo.molar', '1.0.0'));
  assert.equal(calls.at(-1).auth, undefined);
  await assert.rejects(svc.bridge.auth.setSession({ accessToken: '', expiresAt: inAnHour() }), TypeError);
  await assert.rejects(svc.bridge.auth.setSession({ accessToken: 'x', expiresAt: 'soon' }), TypeError);
});

test('a 401 emits auth-required; session sync keeps the session for retry', async (t) => {
  const dir = await tmpDir(t);
  const { svc } = setup(t, dir, () => 401);
  let fired = 0;
  const off = svc.bridge.auth.onAuthRequired(() => { fired++; });
  await svc.bridge.auth.setSession({ accessToken: 'stale', expiresAt: inAnHour() });

  assert.equal(await svc.downloader.wait(svc.downloader.install('endo.molar', '1.0.0')), 'failed');
  assert.equal(fired, 1);

  await svc.sync.recordEvent('s2', { t: 1, name: 'a' });
  await assert.rejects(svc.sync.flush(), /401/); // transient: thrown so the loop backs off and retries
  assert.equal(fired, 2);
  const { readJsonOrNull } = await import('../src/atomic.mjs');
  assert.equal((await readJsonOrNull(`${dir}/outbox/s2.ack.json`))?.rejected, undefined); // not parked

  off();
  await svc.sync.flush().catch(() => {});
  assert.equal(fired, 2); // unsubscribed
});
