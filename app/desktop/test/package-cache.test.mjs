import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import { PackageCache, unsafePathReason } from '../src/package-cache.mjs';
import { tmpDir, keys, makePackage, putObjects, sha } from './helpers.mjs';

const FILES = { 'scene.glb': 'GLB-BYTES', 'textures/enamel.png': 'PNG-BYTES' };

async function fresh(t) {
  const root = await tmpDir(t);
  const k = keys();
  return { root, k, cache: new PackageCache({ root, publicKey: k.publicPem }) };
}

test('path safety rules', () => {
  for (const bad of ['../x', 'a/../b', '/abs', 'C:/x', 'c:x', 'a\\b', 'a//b', './a', '', 'CON', 'a/nul.txt', 'a.']) {
    assert.ok(unsafePathReason(bad), `should reject ${JSON.stringify(bad)}`);
  }
  for (const ok of ['scene.glb', 'textures/enamel_01.png', 'a/b/c.json']) assert.equal(unsafePathReason(ok), null);
});

test('install happy path, list, verify, offline availability, atomic (no staging left)', async (t) => {
  const { root, k, cache } = await fresh(t);
  const pkg = makePackage(k.privateKey, FILES);
  await putObjects(cache, FILES);
  const dir = await cache.install(pkg.bytes, pkg.sig);
  assert.equal(await fs.readFile(path.join(dir, 'textures', 'enamel.png'), 'utf8'), 'PNG-BYTES');
  const list = await cache.list();
  assert.equal(list.length, 1);
  assert.equal(list[0].sizeBytes, 18);
  assert.ok(!Number.isNaN(Date.parse(list[0].installedAt)));
  assert.deepEqual(await cache.verifyInstalled('endo.molar', '1.0.0'), { ok: true, errors: [] });
  const off = await cache.availableOffline('endo.molar', '1.0.0');
  assert.equal(off.manifest.entry.path, 'scene.glb');
  assert.deepEqual(await fs.readdir(path.join(root, 'staging')), []);
  await assert.rejects(cache.install(pkg.bytes, pkg.sig), /already installed/);
  assert.equal(await cache.remove('endo.molar', '1.0.0'), true);
  assert.deepEqual(await cache.list(), []);
});

test('bad signature rejected (wrong key and tampered bytes)', async (t) => {
  const { k, cache } = await fresh(t);
  await putObjects(cache, FILES);
  const other = keys();
  const pkg = makePackage(other.privateKey, FILES);
  await assert.rejects(cache.install(pkg.bytes, pkg.sig), { code: 'bad_signature' });
  const good = makePackage(k.privateKey, FILES);
  const tampered = Buffer.from(good.bytes.toString().replace('Molar access', 'Molar accesz'));
  await assert.rejects(cache.install(tampered, good.sig), { code: 'bad_signature' });
  assert.throws(() => new PackageCache({ root: 'x', publicKey: null }).parseManifest(good.bytes, good.sig), { code: 'no_public_key' });
});

test('../ path in a signed manifest rejected', async (t) => {
  const { k, cache } = await fresh(t);
  const pkg = makePackage(k.privateKey, { 'scene.glb': 'G', '../evil.dll': 'E' });
  await assert.rejects(cache.install(pkg.bytes, pkg.sig), { code: 'unsafe_path' });
});

test('hash mismatch: corrupted object refused on add and on install', async (t) => {
  const { k, cache, root } = await fresh(t);
  const pkg = makePackage(k.privateKey, FILES);
  const src = path.join(root, 'dl.part');
  await fs.writeFile(src, 'NOT-THE-GLB');
  await assert.rejects(cache.addObject(src, sha('GLB-BYTES')), { code: 'hash_mismatch' });
  // Object store corrupted after download: install must still catch it.
  await putObjects(cache, FILES);
  await fs.writeFile(cache.objectPath(sha('GLB-BYTES')), 'GLB-BYTEZ');
  await assert.rejects(cache.install(pkg.bytes, pkg.sig), /mismatch/);
  assert.deepEqual(await cache.list(), []);
});

test('unlisted file or tampered file in an installed folder fails re-verification', async (t) => {
  const { k, cache } = await fresh(t);
  const pkg = makePackage(k.privateKey, FILES);
  await putObjects(cache, FILES);
  const dir = await cache.install(pkg.bytes, pkg.sig);
  await fs.writeFile(path.join(dir, 'textures', 'extra.dll'), 'x');
  let v = await cache.verifyInstalled('endo.molar', '1.0.0');
  assert.equal(v.ok, false);
  assert.match(v.errors[0], /unlisted file: textures\/extra.dll/);
  await fs.rm(path.join(dir, 'textures', 'extra.dll'));
  await fs.writeFile(path.join(dir, 'scene.glb'), 'GLB-BYTEZ');
  v = await cache.verifyInstalled('endo.molar', '1.0.0');
  assert.match(v.errors[0], /hash mismatch: scene.glb/);
  assert.equal(await cache.availableOffline('endo.molar', '1.0.0'), null);
});

test('incremental plan only lists objects not in the store', async (t) => {
  const { k, cache } = await fresh(t);
  await putObjects(cache, { 'scene.glb': 'GLB-BYTES' });
  const v2 = makePackage(k.privateKey, { ...FILES, 'scene.glb': 'GLB-BYTES', 'textures/dentin.png': 'NEW', 'copy.png': 'PNG-BYTES' }, { version: '1.1.0' });
  const plan = await cache.plan(v2.manifest);
  assert.deepEqual(plan.missing.map((o) => o.sha256).sort(), [sha('PNG-BYTES'), sha('NEW')].sort());
  assert.equal(plan.missingBytes, 9 + 3);
});

test('manifest must list entry and use valid kinds', async (t) => {
  const { k, cache } = await fresh(t);
  const pkg = makePackage(k.privateKey, FILES, { entry: { kind: 'gltf', path: 'missing.glb' } });
  assert.throws(() => cache.parseManifest(pkg.bytes, pkg.sig), /entry.path/);
});

// Unity's PackageVerifier rejects any file that is not listed or manifest.json/manifest.sig,
// so the installed folder must contain exactly that (install record lives under <root>/installed/).
test('installed folder holds only listed files + manifest.json + manifest.sig (Unity-compatible)', async (t) => {
  const { root, k, cache } = await fresh(t);
  const pkg = makePackage(k.privateKey, FILES);
  await putObjects(cache, FILES);
  const dir = await cache.install(pkg.bytes, pkg.sig);
  const walk = async (d, pre = '') => (await Promise.all((await fs.readdir(d, { withFileTypes: true })).map((e) =>
    e.isDirectory() ? walk(path.join(d, e.name), `${pre}${e.name}/`) : [`${pre}${e.name}`]))).flat();
  assert.deepEqual((await walk(dir)).sort(), ['manifest.json', 'manifest.sig', 'scene.glb', 'textures/enamel.png']);
  assert.ok(Date.parse((await cache.list())[0].installedAt));
  await fs.writeFile(path.join(dir, '.installed.json'), '{}'); // the old marker is now an unlisted file
  assert.equal((await cache.verifyInstalled('endo.molar', '1.0.0')).ok, false);
  await fs.rm(path.join(dir, '.installed.json'));
  assert.equal(await cache.remove('endo.molar', '1.0.0'), true);
  await assert.rejects(fs.access(path.join(root, 'installed', 'endo.molar', '1.0.0.json')));
});
