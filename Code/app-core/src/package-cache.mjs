// Content-addressed package cache (contracts/README.md section 2).
//   <root>/objects/<sha256>                    every file ever downloaded, named by its hash
//   <root>/packages/<id>/<version>/            installed version: files + manifest.json + manifest.sig ONLY (Unity rejects any other file)
//   <root>/installed/<id>/<version>.json         install record (kept outside the package folder)
//   <root>/staging/                            install work area (same volume, so rename is atomic)
import fs from 'node:fs/promises';
import { createReadStream, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import crypto from 'node:crypto';

const ID_RE = /^[a-z0-9]+(?:[.-][a-z0-9]+)*$/;
const SEMVER_RE = /^\d+\.\d+\.\d+$/;
const SHA_RE = /^[0-9a-f]{64}$/;
const KINDS = new Set(['model', 'texture', 'environment', 'animation', 'config', 'assetbundle', 'other']);
const RESERVED = new Set(['manifest.json', 'manifest.sig']);
const WIN_RESERVED = /^(con|prn|aux|nul|com[1-9]|lpt[1-9])(\..*)?$/i;

export class PackageError extends Error {
  constructor(code, message) { super(message); this.code = code; }
}

/** Returns null if the manifest path is safe, else a reason string. */
export function unsafePathReason(p) {
  if (typeof p !== 'string' || p.length === 0) return 'empty path';
  if (p.includes('\\')) return 'backslash in path';
  if (p.includes('\0')) return 'NUL in path';
  if (p.startsWith('/')) return 'absolute path';
  if (/^[A-Za-z]:/.test(p)) return 'drive letter';
  for (const seg of p.split('/')) {
    if (seg === '' || seg === '.' || seg === '..') return `bad segment "${seg}"`;
    if (WIN_RESERVED.test(seg) || /[<>:"|?*]/.test(seg) || /[. ]$/.test(seg)) return `segment not portable "${seg}"`;
  }
  return null;
}

export async function sha256File(file) {
  const h = crypto.createHash('sha256');
  for await (const chunk of createReadStream(file)) h.update(chunk);
  return h.digest('hex');
}

/** Bundled backend signing public key (written by Code/backend/scripts/gen_signing_key.py). */
export const DEFAULT_PUBLIC_KEY_FILE = fileURLToPath(new URL('../config/package-signing-public.pem', import.meta.url));

/** PEM text, or null (every install is then refused). Precedence: explicit file > SURGIFLOW_PUBLIC_KEY_FILE > bundled. */
export function loadPublicKey(file = process.env.SURGIFLOW_PUBLIC_KEY_FILE || DEFAULT_PUBLIC_KEY_FILE) {
  try { return readFileSync(file, 'utf8'); } catch { return null; }
}

export function verifySignature(manifestBytes, sigBase64, publicKey) {
  if (!publicKey) throw new PackageError('no_public_key', 'no package signing public key configured');
  const key = publicKey instanceof crypto.KeyObject ? publicKey : crypto.createPublicKey(publicKey);
  if (key.asymmetricKeyType !== 'ed25519') throw new PackageError('bad_public_key', 'public key is not Ed25519');
  const sig = Buffer.from(String(sigBase64 ?? '').trim(), 'base64');
  let ok = false;
  try { ok = sig.length === 64 && crypto.verify(null, manifestBytes, key, sig); } catch { ok = false; }
  if (!ok) throw new PackageError('bad_signature', 'manifest signature is invalid');
}

/** Structural checks for the fields the shell relies on (subset of package-manifest.schema.json). */
export function checkManifest(m) {
  const bad = (msg) => { throw new PackageError('bad_manifest', msg); };
  if (!m || typeof m !== 'object' || Array.isArray(m)) bad('manifest is not an object');
  if (m.schema !== 1) bad('schema must be 1');
  if (!ID_RE.test(m.id ?? '')) bad('invalid id');
  if (!SEMVER_RE.test(m.version ?? '')) bad('invalid version');
  if (!SEMVER_RE.test(m.minRuntime ?? '')) bad('invalid minRuntime');
  if (typeof m.title !== 'string' || !m.title) bad('missing title');
  if (!m.entry || !['gltf', 'assetbundle'].includes(m.entry.kind) || typeof m.entry.path !== 'string') bad('invalid entry');
  if (!['draft', 'internal-review', 'clinician-reviewed'].includes(m.validation?.status)) bad('invalid validation.status');
  if (!Array.isArray(m.files)) bad('files must be an array');
  const seen = new Set();
  for (const f of m.files) {
    const why = unsafePathReason(f?.path);
    if (why) throw new PackageError('unsafe_path', `${f?.path}: ${why}`);
    if (RESERVED.has(f.path)) throw new PackageError('unsafe_path', `${f.path}: reserved name`);
    const key = f.path.toLowerCase(); // case-insensitive filesystems would merge these
    if (seen.has(key)) bad(`duplicate path ${f.path}`);
    seen.add(key);
    if (!SHA_RE.test(f.sha256 ?? '')) bad(`${f.path}: invalid sha256`);
    if (!Number.isSafeInteger(f.size) || f.size < 0) bad(`${f.path}: invalid size`);
    if (!KINDS.has(f.kind)) bad(`${f.path}: invalid kind`);
  }
  if (!m.files.some((f) => f.path === m.entry.path)) bad('entry.path is not a listed file');
  return m;
}

async function listFilesRecursive(dir, base = dir) {
  const out = [];
  for (const ent of await fs.readdir(dir, { withFileTypes: true })) {
    const full = path.join(dir, ent.name);
    const rel = path.relative(base, full).split(path.sep).join('/');
    if (ent.isSymbolicLink()) out.push({ rel, symlink: true });
    else if (ent.isDirectory()) out.push(...await listFilesRecursive(full, base));
    else out.push({ rel });
  }
  return out;
}

export class PackageCache {
  /** @param {{root:string, publicKey: string|crypto.KeyObject}} o publicKey is PEM (or KeyObject) of the backend signing key */
  constructor({ root, publicKey }) {
    if (!root) throw new Error('root required');
    this.root = root;
    this.publicKey = publicKey;
  }

  objectPath(sha) {
    if (!SHA_RE.test(sha)) throw new PackageError('bad_hash', 'invalid sha256');
    return path.join(this.root, 'objects', sha);
  }

  versionDir(id, version) {
    if (!ID_RE.test(id) || !SEMVER_RE.test(version)) throw new PackageError('bad_id', 'invalid id or version');
    return path.join(this.root, 'packages', id, version);
  }

  /** Verify signature then structure; returns the parsed manifest. */
  parseManifest(manifestBytes, sigBase64) {
    verifySignature(manifestBytes, sigBase64, this.publicKey);
    let m;
    try { m = JSON.parse(Buffer.from(manifestBytes).toString('utf8')); } catch { throw new PackageError('bad_manifest', 'manifest is not JSON'); }
    return checkManifest(m);
  }

  async hasObject(sha) {
    try { await fs.access(this.objectPath(sha)); return true; } catch { return false; }
  }

  /** Incremental plan: which objects must be downloaded. Identical hashes across paths are fetched once. */
  async plan(manifest) {
    const missing = new Map();
    let totalBytes = 0;
    for (const f of manifest.files) {
      totalBytes += f.size;
      if (!missing.has(f.sha256) && !(await this.hasObject(f.sha256))) missing.set(f.sha256, { sha256: f.sha256, size: f.size });
    }
    const list = [...missing.values()];
    return { missing: list, missingBytes: list.reduce((a, o) => a + o.size, 0), totalBytes };
  }

  /** Move a downloaded file into objects/ after checking its hash (and size if given). */
  async addObject(srcFile, sha, size) {
    const dest = this.objectPath(sha);
    const actual = await sha256File(srcFile);
    if (actual !== sha) throw new PackageError('hash_mismatch', `hash mismatch for ${sha}`);
    if (size != null && (await fs.stat(srcFile)).size !== size) throw new PackageError('size_mismatch', `size mismatch for ${sha}`);
    await fs.mkdir(path.dirname(dest), { recursive: true });
    await fs.rename(srcFile, dest);
    return dest;
  }

  /**
   * Build <id>/<version> from objects in a staging dir, verify it, then rename into place.
   * All objects must already be present (see plan()).
   */
  async install(manifestBytes, sigBase64) {
    const m = this.parseManifest(manifestBytes, sigBase64);
    const finalDir = this.versionDir(m.id, m.version);
    if (await this._exists(finalDir)) throw new PackageError('already_installed', `${m.id}@${m.version} is already installed`);
    const { missing } = await this.plan(m);
    if (missing.length) throw new PackageError('missing_objects', `${missing.length} object(s) not downloaded`);

    const stage = path.join(this.root, 'staging', `${m.id}-${m.version}-${crypto.randomBytes(6).toString('hex')}`);
    await fs.mkdir(stage, { recursive: true });
    try {
      for (const f of m.files) {
        const dest = path.join(stage, ...f.path.split('/'));
        await fs.mkdir(path.dirname(dest), { recursive: true });
        await fs.copyFile(this.objectPath(f.sha256), dest);
      }
      await fs.writeFile(path.join(stage, 'manifest.json'), manifestBytes);
      await fs.writeFile(path.join(stage, 'manifest.sig'), String(sigBase64));
      const errors = await this._verifyDir(stage);
      if (errors.length) throw new PackageError('verify_failed', errors.join('; '));
      await fs.mkdir(path.dirname(finalDir), { recursive: true });
      await fs.rename(stage, finalDir);
      await fs.mkdir(path.dirname(this._recordPath(m.id, m.version)), { recursive: true });
      await fs.writeFile(this._recordPath(m.id, m.version), JSON.stringify({ installedAt: new Date().toISOString() }));
    } catch (err) {
      await fs.rm(stage, { recursive: true, force: true }); // only our own staging dir
      throw err;
    }
    return finalDir;
  }

  _recordPath(id, version) { return path.join(this.root, 'installed', id, `${version}.json`); }

  async _exists(p) { try { await fs.access(p); return true; } catch { return false; } }

  /** Full check of an installed folder: signature, hashes, sizes, unlisted files, symlinks. Returns error strings. */
  async _verifyDir(dir) {
    const errors = [];
    let m;
    try {
      const bytes = await fs.readFile(path.join(dir, 'manifest.json'));
      const sig = await fs.readFile(path.join(dir, 'manifest.sig'), 'utf8');
      m = this.parseManifest(bytes, sig);
    } catch (err) {
      return [err.message];
    }
    const listed = new Map(m.files.map((f) => [f.path, f]));
    for (const { rel, symlink } of await listFilesRecursive(dir)) {
      if (symlink) errors.push(`symlink not allowed: ${rel}`);
      else if (!listed.has(rel) && !RESERVED.has(rel)) errors.push(`unlisted file: ${rel}`);
    }
    for (const f of m.files) {
      const file = path.join(dir, ...f.path.split('/'));
      try {
        const st = await fs.lstat(file);
        if (!st.isFile()) { errors.push(`not a regular file: ${f.path}`); continue; }
        if (st.size !== f.size) { errors.push(`size mismatch: ${f.path}`); continue; }
        if ((await sha256File(file)) !== f.sha256) errors.push(`hash mismatch: ${f.path}`);
      } catch {
        errors.push(`missing file: ${f.path}`);
      }
    }
    return errors;
  }

  /** Re-verify an installed version on demand (works fully offline). */
  async verifyInstalled(id, version) {
    const dir = this.versionDir(id, version);
    if (!(await this._exists(dir))) return { ok: false, errors: ['not installed'] };
    const errors = await this._verifyDir(dir);
    return { ok: errors.length === 0, errors };
  }

  /** Offline availability: installed and verified now. Returns {dir, manifest} or null. */
  async availableOffline(id, version) {
    const { ok } = await this.verifyInstalled(id, version);
    if (!ok) return null;
    const dir = this.versionDir(id, version);
    const manifest = JSON.parse(await fs.readFile(path.join(dir, 'manifest.json'), 'utf8'));
    return { dir, manifest };
  }

  /** Bridge packages.list() shape. Lists what is on disk; use verifyInstalled before launching. */
  async list() {
    const out = [];
    const pkgRoot = path.join(this.root, 'packages');
    let ids = [];
    try { ids = await fs.readdir(pkgRoot); } catch { return out; }
    for (const id of ids) {
      if (!ID_RE.test(id)) continue;
      for (const version of await fs.readdir(path.join(pkgRoot, id)).catch(() => [])) {
        if (!SEMVER_RE.test(version)) continue;
        const dir = path.join(pkgRoot, id, version);
        try {
          const m = JSON.parse(await fs.readFile(path.join(dir, 'manifest.json'), 'utf8'));
          // Record may be missing if the app died right after the rename: fall back to the folder time.
          const installedAt = await fs.readFile(this._recordPath(id, version), 'utf8')
            .then((t) => JSON.parse(t).installedAt, async () => (await fs.stat(dir)).mtime.toISOString());
          out.push({ id, version, sizeBytes: m.files.reduce((a, f) => a + f.size, 0), installedAt });
        } catch { /* half-written or foreign folder: not listed */ }
      }
    }
    return out;
  }

  /** Remove an installed version folder. Objects stay in the store (shared across versions). */
  async remove(id, version) {
    const dir = this.versionDir(id, version);
    if (!(await this._exists(dir))) return false;
    // Rename first so a crash mid-delete never leaves a half version that list() would show.
    const trash = path.join(this.root, 'staging', `removing-${id}-${version}-${crypto.randomBytes(6).toString('hex')}`);
    await fs.mkdir(path.dirname(trash), { recursive: true });
    await fs.rename(dir, trash);
    await fs.rm(trash, { recursive: true, force: true });
    await fs.rm(this._recordPath(id, version), { force: true });
    return true;
  }
}
