// BUG-003 cross-language check: pipeline builds the manifest, the backend's real signing code signs it with the
// dev private key, and the shell verifies + installs it with the bundled public key (config/package-signing-public.pem).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import { existsSync } from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { PackageCache, loadPublicKey, DEFAULT_PUBLIC_KEY_FILE } from '../src/package-cache.mjs';
import { tmpDir } from './helpers.mjs';

const APP = fileURLToPath(new URL('../../', import.meta.url));
const BACKEND = path.join(APP, 'backend');
const PY = path.join(BACKEND, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
const PRIVATE_KEY = path.join(BACKEND, '.secrets', 'manifest_signing_key.pem');
const skip = !existsSync(PY) || !existsSync(PRIVATE_KEY) || !existsSync(DEFAULT_PUBLIC_KEY_FILE)
  ? 'needs Code/backend/.venv and the dev keypair (python -m scripts.gen_signing_key)' : false;

const SIGN = `
import sys
from pathlib import Path
from app.core.config import Settings
from app.core.security import sign_manifest
s = Settings(jwt_secret="x" * 40, signing_key_path=Path(sys.argv[1]))
Path(sys.argv[3]).write_text(sign_manifest(s, Path(sys.argv[2]).read_bytes()))
`;

test('pipeline-built, backend-signed package installs with the bundled key; tampering is rejected', { skip }, async (t) => {
  const tmp = await tmpDir(t);
  const exp = path.join(tmp, 'export');
  await fs.mkdir(path.join(exp, 'textures'), { recursive: true });
  await fs.writeFile(path.join(exp, 'scene.glb'), Buffer.from('glTF-test-binary'.repeat(64)));
  await fs.writeFile(path.join(exp, 'textures', 'enamel.png'), Buffer.from('png-bytes'));

  execFileSync(PY, [path.join(APP, '..', 'Simulations', 'pipeline', 'packager', 'build_package.py'), exp, '--id', 'endo.roundtrip', '--version', '1.0.0',
    '--title', 'Round trip', '--min-runtime', '0.1.0', '--entry', 'scene.glb'], { stdio: 'pipe' });
  const manifestFile = path.join(exp, 'manifest.json');
  const sigFile = path.join(exp, 'manifest.sig');
  execFileSync(PY, ['-c', SIGN, PRIVATE_KEY, manifestFile, sigFile], { cwd: BACKEND, stdio: 'pipe' });

  const bytes = await fs.readFile(manifestFile);
  const sig = await fs.readFile(sigFile, 'utf8');
  const cache = new PackageCache({ root: path.join(tmp, 'cache'), publicKey: loadPublicKey() }); // bundled default
  assert.ok(cache.publicKey, 'bundled public key loaded');

  // Tampered manifest (same signature) is refused before anything is installed.
  const tampered = Buffer.from(bytes.toString('utf8').replace('Round trip', 'Round trap'));
  assert.throws(() => cache.parseManifest(tampered, sig), { code: 'bad_signature' });

  const manifest = cache.parseManifest(bytes, sig);
  for (const f of manifest.files) {
    const part = path.join(tmp, `${f.sha256}.part`);
    await fs.copyFile(path.join(exp, ...f.path.split('/')), part);
    await cache.addObject(part, f.sha256, f.size);
  }
  await assert.rejects(cache.install(tampered, sig), { code: 'bad_signature' });
  await cache.install(bytes, sig);
  const pkg = await cache.availableOffline('endo.roundtrip', '1.0.0');
  assert.equal(pkg?.manifest.entry.path, 'scene.glb');
  assert.deepEqual((await cache.list()).map((p) => `${p.id}@${p.version}`), ['endo.roundtrip@1.0.0']);
});

test('public key file override: explicit path, then env, then bundled; missing file means no key', () => {
  assert.equal(loadPublicKey(path.join(APP, 'no-such-key.pem')), null);
  const prev = process.env.SURGIFLOW_PUBLIC_KEY_FILE;
  process.env.SURGIFLOW_PUBLIC_KEY_FILE = path.join(APP, 'no-such-key.pem');
  try { assert.equal(loadPublicKey(), null); } finally {
    if (prev === undefined) delete process.env.SURGIFLOW_PUBLIC_KEY_FILE; else process.env.SURGIFLOW_PUBLIC_KEY_FILE = prev;
  }
  if (existsSync(DEFAULT_PUBLIC_KEY_FILE)) assert.match(loadPublicKey(), /BEGIN PUBLIC KEY/);
});
