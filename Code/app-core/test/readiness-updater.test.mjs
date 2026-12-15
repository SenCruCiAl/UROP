import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import { compareSemver, checkForUpdate, latestUrl } from '../src/updater.mjs';
import { checkReadiness } from '../src/readiness.mjs';
import { PackageCache } from '../src/package-cache.mjs';
import { tmpDir, keys, makePackage, putObjects } from './helpers.mjs';

test('semver compare', () => {
  assert.equal(compareSemver('1.2.3', '1.2.3'), 0);
  assert.equal(compareSemver('1.10.0', '1.9.9'), 1);
  assert.equal(compareSemver('1.0.0-beta', '1.0.0'), -1);
  assert.equal(compareSemver('1.0.0-alpha.2', '1.0.0-alpha.10'), -1);
  assert.equal(compareSemver('1.0.0-alpha', '1.0.0-alpha.1'), -1);
  assert.throws(() => compareSemver('1.0', '1.0.0'));
});

test('checkForUpdate calls the contract route and parses {version, minSupported, notesUrl}', async () => {
  const urls = [];
  const reply = { version: '0.2.0', minSupported: '0.1.0', notesUrl: 'https://example.test/n' };
  const fetch = async (url) => { urls.push(url); return { ok: true, json: async () => reply }; };
  const api = 'http://h/api/v1/';
  assert.deepEqual(await checkForUpdate({ currentVersion: '0.1.0', apiBaseUrl: api, platform: 'win32-x64', fetch }), { available: true, version: '0.2.0' });
  assert.equal(urls[0], 'http://h/api/v1/app/latest?platform=win32-x64&channel=stable');
  assert.deepEqual(await checkForUpdate({ currentVersion: '0.2.0', apiBaseUrl: api, platform: 'win32-x64', channel: 'beta', fetch }), { available: false });
  assert.equal(urls[1], 'http://h/api/v1/app/latest?platform=win32-x64&channel=beta');
  assert.equal(latestUrl('http://h/api/v1'), `http://h/api/v1/app/latest?platform=${process.platform}-${process.arch}&channel=stable`);
  const offline = async () => { throw new Error('ENOTFOUND'); };
  assert.deepEqual(await checkForUpdate({ currentVersion: '0.1.0', apiBaseUrl: api, fetch: offline }), { available: false });
  const notFound = async () => ({ ok: false, status: 404 });
  assert.deepEqual(await checkForUpdate({ currentVersion: '0.1.0', apiBaseUrl: api, fetch: notFound }), { available: false });
  const garbage = async () => ({ ok: true, json: async () => ({ version: 'latest' }) });
  assert.deepEqual(await checkForUpdate({ currentVersion: '0.1.0', apiBaseUrl: api, fetch: garbage }), { available: false });
});

test('readiness: pass/fail/warn per check, unknowns are warn', async (t) => {
  const root = await tmpDir(t);
  const k = keys();
  const cache = new PackageCache({ root, publicKey: k.publicPem });
  const files = { 'scene.glb': 'G' };
  const pkg = makePackage(k.privateKey, files, { minRuntime: '1.0.0' });
  await putObjects(cache, files);
  await cache.install(pkg.bytes, pkg.sig);
  const exe = path.join(root, 'runtime.exe');
  await fs.writeFile(exe, '');

  const byId = (r) => Object.fromEntries(r.checks.map((c) => [c.id, c]));
  let r = byId(await checkReadiness({ simulationId: 'endo.molar', version: '1.0.0', cache, runtime: { path: exe, version: '0.9.0' }, minFreeBytes: 0 }));
  assert.equal(r.runtime.status, 'pass');
  assert.equal(r.package.status, 'pass');
  assert.equal(r['min-runtime'].status, 'fail');
  assert.equal(r.disk.status, 'pass');
  assert.equal(r.gpu.status, 'warn');
  for (const c of Object.values(r)) assert.ok(['pass', 'warn', 'fail'].includes(c.status) && c.label && typeof c.detail === 'string');

  r = byId(await checkReadiness({ simulationId: 'endo.molar', version: '2.0.0', cache, runtime: { path: path.join(root, 'nope.exe') }, minFreeBytes: Number.MAX_SAFE_INTEGER }));
  assert.equal(r.runtime.status, 'fail');
  assert.equal(r.package.status, 'fail');
  assert.equal(r['min-runtime'].status, 'warn');
  assert.equal(r.disk.status, 'fail');
});
