import { test } from 'node:test';
import assert from 'node:assert/strict';
import { SessionSync } from '../src/session-sync.mjs';
import { tmpDir } from './helpers.mjs';

function fakeBackend() {
  const calls = [];
  let failNext = 0;
  const fetch = async (url, init) => {
    calls.push({ url, body: JSON.parse(init.body) });
    if (failNext > 0) { failNext--; return { ok: false, status: 503 }; }
    return { ok: true, status: 200 };
  };
  return { calls, fetch, fail: (n) => { failNext = n; } };
}

test('outbox keeps records offline, retries, then sends each seq once and the end record', async (t) => {
  const dir = await tmpDir(t);
  const be = fakeBackend();
  const sync = new SessionSync({ dir, baseUrl: 'http://api/api/v1', fetch: be.fetch });
  assert.equal(await sync.recordEvent('s1', { t: 1, name: 'a' }), 0);
  assert.equal(await sync.recordEvent('s1', { t: 2, name: 'b' }), 1);
  await sync.recordEnd('s1', { status: 'interrupted' });

  be.fail(1);
  await assert.rejects(sync.flush(), /503/);
  await sync.flush();
  await sync.flush(); // nothing left: no duplicate sends
  const eventPosts = be.calls.filter((c) => c.url.endsWith('/events'));
  assert.equal(eventPosts.length, 2); // failed attempt + success
  assert.deepEqual(eventPosts[1].body.events.map((e) => e.seq), [0, 1]);
  const ends = be.calls.filter((c) => c.url.endsWith('/end'));
  assert.equal(ends.length, 1);
  assert.equal(ends[0].body.status, 'interrupted');
});

test('seq continues across restarts and only new events are sent', async (t) => {
  const dir = await tmpDir(t);
  const be = fakeBackend();
  const a = new SessionSync({ dir, baseUrl: 'http://api', fetch: be.fetch });
  await a.recordEvent('s2', { t: 1, name: 'a' });
  await a.flush();
  const b = new SessionSync({ dir, baseUrl: 'http://api', fetch: be.fetch }); // app restarted
  assert.equal(await b.recordEvent('s2', { t: 2, name: 'b' }), 1);
  await b.flush();
  assert.deepEqual(be.calls.map((c) => c.body.events.map((e) => e.seq)), [[0], [1]]);
});

test('backoff grows exponentially and is capped', () => {
  const s = new SessionSync({ dir: '.', baseUrl: 'x', backoffBaseMs: 100, backoffMaxMs: 1000 });
  const d = [1, 2, 3, 4, 5, 6].map((f) => { s.failures = f; return s.nextDelayMs(); });
  assert.deepEqual(d, [100, 200, 400, 800, 1000, 1000]);
});

test('background loop retries until the backend comes back', async (t) => {
  const dir = await tmpDir(t);
  const be = fakeBackend();
  const sync = new SessionSync({ dir, baseUrl: 'http://api', fetch: be.fetch, backoffBaseMs: 10 });
  await sync.recordEvent('s3', { t: 1, name: 'a' });
  be.fail(2);
  sync.start(10_000);
  t.after(() => sync.stop());
  while (be.calls.length < 3 || sync.failures !== 0) await new Promise((r) => setTimeout(r, 5));
  assert.equal(be.calls.length, 3); // two 503s, then success; the next tick is 10 s away
});

test('rejects unsafe session ids and invalid end status', async (t) => {
  const sync = new SessionSync({ dir: await tmpDir(t), baseUrl: 'x' });
  await assert.rejects(sync.recordEvent('../x', { t: 0, name: 'a' }), /invalid sessionId/);
  assert.throws(() => sync.recordEnd('s', { status: 'validated' }), /invalid end status/);
});

test('a permanently rejected session (4xx) is parked and does not block other sessions', async (t) => {
  const dir = await tmpDir(t);
  const posted = [];
  const fetch = async (url) => {
    posted.push(url);
    return { ok: !url.includes('/bad/'), status: url.includes('/bad/') ? 422 : 200 };
  };
  const sync = new SessionSync({ dir, baseUrl: 'http://api', fetch });
  await sync.recordEvent('bad', { t: 1, name: 'a' });
  await sync.recordEvent('good', { t: 1, name: 'a' });
  assert.equal((await sync.flush()).sent, 1);
  assert.ok(posted.some((u) => u.includes('/good/')));
  posted.length = 0;
  await sync.flush(); // parked session is not retried
  assert.ok(!posted.some((u) => u.includes('/bad/')));
});
