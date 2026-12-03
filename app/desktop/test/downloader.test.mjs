import { test } from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';
import { once } from 'node:events';
import { PackageCache } from '../src/package-cache.mjs';
import { Downloader } from '../src/downloader.mjs';
import { tmpDir, keys, makePackage, sha } from './helpers.mjs';

const BIG = 'G'.repeat(200_000);
const FILES = { 'scene.glb': BIG, 'textures/enamel.png': 'PNG-BYTES' };

// Minimal backend: manifest, sig, and Range-capable object endpoint.
async function server(t, pkg, { corrupt = new Set() } = {}) {
  const byHash = new Map(Object.values(pkg.files).map((c) => [sha(c), Buffer.from(c)]));
  const log = [];
  const srv = http.createServer((req, res) => {
    log.push({ url: req.url, range: req.headers.range });
    const base = `/api/v1/packages/${pkg.manifest.id}/${pkg.manifest.version}`;
    if (req.url === `${base}/manifest`) return res.end(pkg.bytes);
    if (req.url === `${base}/manifest.sig`) return res.end(pkg.sig);
    const m = /^\/api\/v1\/packages\/objects\/([0-9a-f]{64})$/.exec(req.url);
    if (!m || !byHash.has(m[1])) { res.statusCode = 404; return res.end(); }
    let body = byHash.get(m[1]);
    if (corrupt.has(m[1])) body = Buffer.from(body.toString().replace(/^./, 'X'));
    const r = /^bytes=(\d+)-$/.exec(req.headers.range ?? '');
    if (r) {
      const start = Number(r[1]);
      res.writeHead(206, { 'content-range': `bytes ${start}-${body.length - 1}/${body.length}`, 'content-length': body.length - start });
      return res.end(body.subarray(start));
    }
    res.writeHead(200, { 'content-length': body.length });
    res.end(body);
  });
  srv.listen(0, '127.0.0.1');
  await once(srv, 'listening');
  t.after(() => srv.close());
  return { base: `http://127.0.0.1:${srv.address().port}/api/v1`, log };
}

async function setup(t, opts) {
  const root = await tmpDir(t);
  const k = keys();
  const pkg = makePackage(k.privateKey, FILES);
  const { base, log } = await server(t, pkg, opts);
  const cache = new PackageCache({ root, publicKey: k.publicPem });
  const dl = new Downloader({ cache, baseUrl: base, concurrency: 1 });
  const progress = [];
  dl.on('progress', (p) => progress.push(p));
  return { cache, dl, progress, log, pkg };
}

test('downloads, verifies and installs with progress states', async (t) => {
  const { cache, dl, progress } = await setup(t);
  const jobId = dl.install('endo.molar', '1.0.0');
  assert.equal(await dl.wait(jobId), 'installed');
  const states = [...new Set(progress.map((p) => p.state))];
  assert.deepEqual(states, ['queued', 'downloading', 'verifying', 'installed']);
  const last = progress.at(-1);
  assert.equal(last.bytesDone, last.bytesTotal);
  assert.equal(last.bytesTotal, BIG.length + 9);
  assert.equal((await cache.verifyInstalled('endo.molar', '1.0.0')).ok, true);
});

test('resumes a partial object with HTTP Range', async (t) => {
  const { cache, dl, log } = await setup(t);
  const part = cache.objectPath(sha(BIG)) + '.part';
  await fs.mkdir(path.dirname(part), { recursive: true });
  await fs.writeFile(part, BIG.slice(0, 1234));
  assert.equal(await dl.wait(dl.install('endo.molar', '1.0.0')), 'installed');
  assert.ok(log.some((l) => l.range === 'bytes=1234-'));
  assert.equal(await fs.readFile(cache.objectPath(sha(BIG)), 'utf8'), BIG);
});

test('incremental: objects already in the store are not downloaded', async (t) => {
  const { cache, dl, log } = await setup(t);
  await fs.mkdir(path.dirname(cache.objectPath(sha(BIG))), { recursive: true });
  await fs.writeFile(cache.objectPath(sha(BIG)), BIG);
  assert.equal(await dl.wait(dl.install('endo.molar', '1.0.0')), 'installed');
  assert.ok(!log.some((l) => l.url.endsWith(sha(BIG))));
});

test('hash mismatch fails the job and keeps nothing', async (t) => {
  const { cache, dl, progress } = await setup(t, { corrupt: new Set([sha('PNG-BYTES')]) });
  assert.equal(await dl.wait(dl.install('endo.molar', '1.0.0')), 'failed');
  assert.match(progress.at(-1).error, /hash mismatch/);
  await assert.rejects(fs.access(cache.objectPath(sha('PNG-BYTES'))));
  await assert.rejects(fs.access(cache.objectPath(sha('PNG-BYTES')) + '.part'));
  assert.deepEqual(await cache.list(), []);
});

test('cancel a queued job', async (t) => {
  const { dl, progress } = await setup(t);
  const a = dl.install('endo.molar', '1.0.0');
  const b = dl.install('endo.other', '1.0.0'); // queued behind a (concurrency 1)
  dl.cancel(b);
  assert.equal(await dl.wait(b), 'failed');
  assert.equal(progress.find((p) => p.jobId === b && p.state === 'failed').error, 'cancelled');
  assert.equal(await dl.wait(a), 'installed');
});
