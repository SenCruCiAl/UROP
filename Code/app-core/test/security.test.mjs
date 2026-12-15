// Security pass S1 regression tests (shell policy, backend pinning, downloader limits).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';
import { once } from 'node:events';
import { isAppUrl, resolveAppFile } from '../shell/policy.mjs';
import { createServices, assertSecureApiBaseUrl } from '../src/services.mjs';
import { PackageCache } from '../src/package-cache.mjs';
import { Downloader } from '../src/downloader.mjs';
import { tmpDir, keys, makePackage, sha } from './helpers.mjs';

test('S1-01 IPC sender check accepts app://surgiflow frames and nothing else', () => {
  assert.equal(isAppUrl('app://surgiflow/index.html'), true);
  assert.equal(isAppUrl('app://surgiflow/login'), true);
  for (const u of ['app://evil/index.html', 'file:///C:/x/index.html', 'http://127.0.0.1:8000/', 'https://surgiflow/', 'not a url', undefined]) {
    assert.equal(isAppUrl(u), false, String(u));
  }
});

test('S1-02 app:// protocol never serves outside the web root or a directory listing', async (t) => {
  const root = await tmpDir(t);
  await fs.mkdir(path.join(root, 'assets'));
  await fs.writeFile(path.join(root, 'index.html'), 'i');
  await fs.writeFile(path.join(root, 'assets', 'a.js'), 'a');
  const index = path.join(root, 'index.html');
  assert.equal(resolveAppFile(root, 'app://surgiflow/assets/a.js'), path.join(root, 'assets', 'a.js'));
  assert.equal(resolveAppFile(root, 'app://surgiflow/'), index);
  assert.equal(resolveAppFile(root, 'app://surgiflow/login'), index); // SPA fallback
  assert.equal(resolveAppFile(root, 'app://surgiflow/assets'), index); // directory -> no listing
  for (const u of ['app://surgiflow/..%2F..%2Fsecret', 'app://surgiflow/%2e%2e%5c%2e%2e%5csecret', 'app://surgiflow/%E0%A4%A', 'app://other/index.html']) {
    assert.equal(resolveAppFile(root, u), null, u);
  }
});

test('S1-03 a non-loopback backend must use https (the bearer token rides on every call)', async (t) => {
  assert.throws(() => assertSecureApiBaseUrl('http://api.example.com/api/v1'), /https/);
  for (const ok of ['https://api.example.com/api/v1', 'http://127.0.0.1:8000/api/v1', 'http://localhost:8000/api/v1', 'http://[::1]:8000/api/v1']) {
    assert.doesNotThrow(() => assertSecureApiBaseUrl(ok), ok);
  }
  const dataDir = await tmpDir(t);
  assert.throws(() => createServices({ appVersion: '0.1.0', dataDir, apiBaseUrl: 'http://api.example.com/api/v1', publicKeyPem: keys().publicPem, runtimePath: 'x.exe' }), /https/);
});

async function listen(t, handler) {
  const srv = http.createServer(handler);
  srv.listen(0, '127.0.0.1');
  await once(srv, 'listening');
  t.after(() => srv.close());
  return `http://127.0.0.1:${srv.address().port}`;
}

test('S1-04 backend calls never follow a redirect carrying the token', async (t) => {
  const hits = [];
  const other = await listen(t, (req, res) => { hits.push(req.headers.authorization); res.end('{}'); });
  const api = await listen(t, (req, res) => { res.writeHead(302, { location: `${other}${req.url}` }); res.end(); });
  const svc = createServices({ appVersion: '0.1.0', dataDir: await tmpDir(t), apiBaseUrl: `${api}/api/v1`, publicKeyPem: keys().publicPem, runtimePath: 'x.exe' });
  t.after(() => svc.stop());
  await svc.bridge.auth.setSession({ accessToken: 'secret-token', expiresAt: new Date(Date.now() + 3600_000).toISOString() });
  assert.equal(await svc.downloader.wait(svc.downloader.install('endo.molar', '1.0.0')), 'failed');
  await svc.sync.recordEvent('s1', { t: 1, name: 'a' });
  await assert.rejects(svc.sync.flush());
  assert.deepEqual(hits, []);
});

async function pkgServer(t, pkg, { extra = 0 } = {}) {
  const byHash = new Map(Object.values(pkg.files).map((c) => [sha(c), Buffer.from(c)]));
  return listen(t, (req, res) => {
    if (req.url.endsWith('/manifest')) return res.end(pkg.bytes);
    if (req.url.endsWith('/manifest.sig')) return res.end(pkg.sig);
    const m = /\/objects\/([0-9a-f]{64})$/.exec(req.url);
    if (!m || !byHash.has(m[1])) { res.statusCode = 404; return res.end(); }
    res.end(Buffer.concat([byHash.get(m[1]), Buffer.alloc(extra, 0x41)]));
  });
}

test('S1-05 an object larger than the manifest says is cut off, not written to disk', async (t) => {
  const { publicPem, privateKey } = keys();
  const pkg = makePackage(privateKey, { 'scene.glb': 'GLB' });
  const base = await pkgServer(t, pkg, { extra: 4 * 1024 * 1024 });
  const cache = new PackageCache({ root: await tmpDir(t), publicKey: publicPem });
  const dl = new Downloader({ cache, baseUrl: `${base}/api/v1` });
  let error;
  dl.on('progress', (p) => { if (p.state === 'failed') error = p.error; });
  assert.equal(await dl.wait(dl.install('endo.molar', '1.0.0')), 'failed');
  assert.match(error, /larger than the manifest/);
});

test('S1-06 a signed manifest for another version is not installed in place of the requested one', async (t) => {
  const { publicPem, privateKey } = keys();
  const old = makePackage(privateKey, { 'scene.glb': 'GLB' }); // signed 1.0.0
  const base = await pkgServer(t, old);
  const cache = new PackageCache({ root: await tmpDir(t), publicKey: publicPem });
  const dl = new Downloader({ cache, baseUrl: `${base}/api/v1` });
  let error;
  dl.on('progress', (p) => { if (p.state === 'failed') error = p.error; });
  assert.equal(await dl.wait(dl.install('endo.molar', '2.0.0')), 'failed');
  assert.match(error, /does not match/);
  assert.deepEqual(await cache.list(), []);
  assert.throws(() => dl.install('../admin', '1.0.0'), /invalid id/);
});
