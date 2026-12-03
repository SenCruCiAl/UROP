import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import crypto from 'node:crypto';

export async function tmpDir(t) {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'sf-desktop-test-'));
  t.after(() => fs.rm(dir, { recursive: true, force: true })); // test temp only
  return dir;
}

export function keys() {
  const { publicKey, privateKey } = crypto.generateKeyPairSync('ed25519');
  return { publicPem: publicKey.export({ type: 'spki', format: 'pem' }), privateKey };
}

const sha = (b) => crypto.createHash('sha256').update(b).digest('hex');

/** Build a signed package from {path: content}. Returns {manifest, bytes, sig, files}. */
export function makePackage(privateKey, files, overrides = {}) {
  const list = Object.entries(files).map(([p, c]) => ({ path: p, sha256: sha(Buffer.from(c)), size: Buffer.byteLength(c), kind: p.endsWith('.glb') ? 'model' : 'other' }))
    .sort((a, b) => (a.path < b.path ? -1 : 1));
  const manifest = {
    schema: 1, id: 'endo.molar', version: '1.0.0', title: 'Molar access', minRuntime: '0.5.0',
    entry: { kind: 'gltf', path: Object.keys(files).find((p) => p.endsWith('.glb')) },
    files: list, validation: { status: 'draft' }, source: { tool: 'test' }, ...overrides,
  };
  const bytes = Buffer.from(JSON.stringify(manifest, null, 2));
  const sig = crypto.sign(null, bytes, privateKey).toString('base64');
  return { manifest, bytes, sig, files };
}

export async function putObjects(cache, files) {
  for (const c of Object.values(files)) {
    const p = cache.objectPath(sha(Buffer.from(c)));
    await fs.mkdir(path.dirname(p), { recursive: true });
    await fs.writeFile(p, c);
  }
}

export { sha };
