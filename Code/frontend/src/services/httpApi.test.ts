// BUG-001 regression: login must hand the session to the desktop shell; logout must clear it.
import { afterEach, describe, expect, it, vi } from 'vitest';

describe('httpApi desktop session handoff', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.resetModules();
    delete (window as unknown as { surgiflow?: unknown }).surgiflow;
  });

  it('calls bridge.auth.setSession on login and bridge.auth.clear on logout', async () => {
    const setSession = vi.fn().mockResolvedValue(undefined);
    const clear = vi.fn().mockResolvedValue(undefined);
    (window as unknown as { surgiflow: unknown }).surgiflow = {
      auth: { setSession, clear, onAuthRequired: () => () => undefined },
    };
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string) =>
        String(url).endsWith('/auth/login')
          ? new Response(JSON.stringify({ accessToken: 'tok', refreshToken: 'ref', expiresIn: 900 }), {
              status: 200,
              headers: { 'content-type': 'application/json' },
            })
          : new Response(JSON.stringify({ id: 'u1' }), { status: 200, headers: { 'content-type': 'application/json' } }),
      ),
    );
    const { httpApi } = await import('./httpApi');

    await httpApi.login('a@example.test', 'pw').catch(() => undefined); // /me shape doesn't matter here
    expect(setSession).toHaveBeenCalledTimes(1);
    const arg = setSession.mock.calls[0][0] as { accessToken: string; expiresAt: string };
    expect(arg.accessToken).toBe('tok');
    expect(Date.parse(arg.expiresAt)).toBeGreaterThan(Date.now());

    await httpApi.logout();
    expect(clear).toHaveBeenCalled();
  });
});

// E2E run regression: the UI crashed on the real backend's JSON (e.g. `compatibility` undefined) and sent
// `device` as a string where POST /sessions needs an object. httpApi now maps backend shapes to UI types.
describe('httpApi maps backend JSON to UI types', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.resetModules();
  });

  const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200, headers: { 'content-type': 'application/json' } });
  const version = { version: '0.1.0', status: 'published', minRuntime: '0.5.0', validationStatus: 'draft', manifestSha256: 'x', createdAt: '2026-11-19T00:00:00Z', publishedAt: '2026-11-19T01:00:00Z' };
  const sim = { id: 'e2e.pipeline-test', title: 'Pipeline test', anatomicalRegion: null, procedureCategory: 'Test', level: null, latestVersion: '0.1.0' };
  const session = { id: 's1', userId: 'u1', simulationId: sim.id, simulationVersion: '0.1.0', device: { kind: 'desktop' }, status: 'completed', resumedFromId: null, createdAt: '2026-11-19T00:00:00Z', startedAt: null, endedAt: '2026-11-19T00:01:00Z', durationMs: 60000, summary: { a: 1 }, eventCount: 1 };

  it('maps simulations, sessions and the session create body', async () => {
    const calls: { url: string; body?: string }[] = [];
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      calls.push({ url: String(url), body: init?.body as string | undefined });
      const u = String(url);
      if (u.endsWith('/simulations')) return json([sim]);
      if (u.endsWith('/manifest')) return json({ files: [{ path: 'a.glb', kind: 'model', size: 10, sha256: 'x' }] });
      if (u.endsWith(`/simulations/${sim.id}`)) return json({ ...sim, description: 'd', hardware: ['desktop', 'haptic'], interactionModes: [], limitations: ['l'], versions: [version] });
      return json(session);
    }));
    const { httpApi } = await import('./httpApi');

    const [summary] = await httpApi.listSimulations({});
    expect(summary).toMatchObject({ id: sim.id, compatibility: [], availability: 'available', validation: { status: 'draft' }, anatomicalRegion: '' });

    const detail = await httpApi.getSimulation(sim.id);
    expect(detail.compatibility).toEqual(['desktop']);
    expect(detail.versions[0]).toMatchObject({ version: '0.1.0', minRuntime: '0.5.0', validation: { status: 'draft' } });
    expect(detail.assets).toEqual([{ path: 'a.glb', kind: 'model', sizeBytes: 10 }]);
    expect(detail.versions[0].sizeBytes).toBe(10);
    expect(detail.procedure).toBeNull(); // backend sent no procedure

    const created = await httpApi.createSession({ simulationId: sim.id, version: '0.1.0', device: 'desktop' });
    expect(JSON.parse(calls.at(-1)!.body!)).toEqual({ simulationId: sim.id, version: '0.1.0', device: { kind: 'desktop' } });
    expect(created).toMatchObject({ version: '0.1.0', device: 'desktop', status: 'completed', startedAt: session.createdAt, events: [] });
  });
});

// APP-INTEGRATION: GET /simulations/{id} carries versions[].procedure (contracts/api-responses.md).
describe('httpApi maps the procedure summary', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.resetModules();
  });
  const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200, headers: { 'content-type': 'application/json' } });
  const procedure = { title: 'P', validationStatus: 'draft', disclaimer: null, steps: [{ id: 'a', title: 'A', goal: 'g' }], instruments: [], metrics: [{ id: 'm', name: 'M', unit: 's' }], errors: [] };
  const base = { id: 'endo.root-canal-access', title: 'Root canal', anatomicalRegion: null, procedureCategory: null, level: null, description: '', hardware: ['desktop', 'AR (phone)'], interactionModes: [], limitations: [] };
  const v = (version: string, status: string, proc: unknown) => ({ version, status, minRuntime: null, validationStatus: 'draft', manifestSha256: null, procedure: proc, createdAt: '2026-12-03T00:00:00Z', publishedAt: null });

  it('uses the latest published version, else the newest visible one', async () => {
    vi.stubGlobal('fetch', vi.fn(async (url: string) =>
      String(url).endsWith('/manifest') ? json({ files: [] })
        : json({ ...base, latestVersion: '0.1.0', versions: [v('0.2.0', 'ready', { ...procedure, title: 'newer' }), v('0.1.0', 'published', procedure)] })));
    const { httpApi } = await import('./httpApi');
    const d = await httpApi.getSimulation(base.id);
    expect(d.procedure).toEqual(procedure);
    expect(d.versions.map((x) => x.procedure?.title)).toEqual(['newer', 'P']);
  });

  it('falls back to the newest version for content managers before publishing', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => json({ ...base, latestVersion: null, versions: [v('0.1.0', 'ready', procedure)] })));
    const { httpApi } = await import('./httpApi');
    expect((await httpApi.getSimulation(base.id)).procedure).toEqual(procedure);
  });
});

// APP-2: admin screens, session review and resume used shapes the backend never sends (contracts/api-responses.md).
describe('httpApi maps admin, session-review and resume shapes', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.resetModules();
  });
  const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200, headers: { 'content-type': 'application/json' } });
  const user = { id: 'u1', email: 'a@x.test', displayName: 'Ann', roles: ['org_admin'], isActive: false, createdAt: '2026-11-01T00:00:00Z', lastLoginAt: '2026-11-02T00:00:00Z' };
  const session = { id: 's2', userId: 'u1', simulationId: 'sim', simulationVersion: '1.0.0', device: { kind: 'desktop' }, status: 'completed', resumedFromId: 's1', createdAt: '2026-11-19T00:00:00Z', startedAt: '2026-11-19T00:00:01Z', endedAt: null, durationMs: null, summary: null, eventCount: 2 };
  const events = [{ seq: 0, t: 0, name: 'step_started', data: {} }, { seq: 1, t: 50, name: 'step_completed', data: { step: 'a' } }];

  function stub() {
    const calls: { url: string; method?: string; body?: string }[] = [];
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      const u = String(url);
      calls.push({ url: u, method: init?.method, body: init?.body as string | undefined });
      if (u.includes('/admin/users')) return json(init?.method === 'PATCH' ? user : [user]);
      if (u.endsWith('/admin/audit')) return json([{ id: 7, at: '2026-11-03T00:00:00Z', actorId: 'u1', action: 'auth.login', targetType: 'session', targetId: 's1', ip: null, details: {} }, { id: 6, at: '2026-11-03T00:00:00Z', actorId: null, action: 'package.ingest', targetType: null, targetId: null, ip: null, details: {} }]);
      if (u.endsWith('/admin/system')) return json({ database: { ok: true }, redis: { ok: false, error: 'ConnectionError' }, workers: { ok: true, workers: ['celery@w1'] } });
      if (u.endsWith('/admin/usage')) return json([
        { day: '2026-11-02', simulationId: 'a', simulationVersion: '1', sessionsTotal: 3, sessionsCompleted: 1, sessionsAborted: 1, sessionsInterrupted: 1, totalDurationMs: 1000 },
        { day: '2026-11-01', simulationId: 'b', simulationVersion: '1', sessionsTotal: 2, sessionsCompleted: 2, sessionsAborted: 0, sessionsInterrupted: 0, totalDurationMs: 500 },
      ]);
      if (u.includes('/events')) return json(events);
      if (u.endsWith('/simulations')) return json([{ id: 'sim', title: 'T', anatomicalRegion: null, procedureCategory: null, level: 'Expert', latestVersion: null }]);
      return json(u.endsWith('/sessions') && init?.method === 'GET' ? [session] : session);
    }));
    return calls;
  }

  it('maps users and sends isActive on suspend', async () => {
    const calls = stub();
    const { httpApi } = await import('./httpApi');
    expect(await httpApi.listUsers()).toEqual([{ id: 'u1', name: 'Ann', email: 'a@x.test', roles: ['org_admin'], status: 'suspended', lastActiveAt: '2026-11-02T00:00:00Z' }]);
    await httpApi.updateUser('u1', { status: 'active', roles: ['trainee'] });
    expect(JSON.parse(calls.at(-1)!.body!)).toEqual({ isActive: true, roles: ['trainee'] });
  });

  it('maps audit, system and usage', async () => {
    stub();
    const { httpApi } = await import('./httpApi');
    expect(await httpApi.listAudit()).toEqual([
      { id: '7', at: '2026-11-03T00:00:00Z', actor: 'Ann', action: 'auth.login', target: 'session s1' },
      { id: '6', at: '2026-11-03T00:00:00Z', actor: 'System', action: 'package.ingest', target: '—' },
    ]);
    const sys = await httpApi.systemStatus();
    expect(sys.components.map((c) => [c.id, c.status])).toEqual([['db', 'ok'], ['redis', 'down'], ['workers', 'ok']]);
    expect(sys.components[2].detail).toContain('celery@w1');
    expect(await httpApi.usageStats()).toMatchObject({ activeUsers: null, sessions: 5, completed: 3, aborted: 1, interrupted: 1, totalDurationMs: 1500 });
  });

  it('loads session events, maps resume link both ways, and leaves unknown level unset', async () => {
    const calls = stub();
    const { httpApi } = await import('./httpApi');
    const s = await httpApi.getSession('s2');
    expect(s).toMatchObject({ resumedFromSessionId: 's1', eventCount: 2, simulationTitle: 'T' });
    expect((await httpApi.listSessions())[0].simulationTitle).toBe('T');
    expect(s.events).toEqual(events);
    expect(calls.some((c) => c.url.endsWith('/sessions/s2/events?limit=5000'))).toBe(true);

    await httpApi.createSession({ simulationId: 'sim', version: '1.0.0', device: 'desktop', resumedFromSessionId: 's1' });
    expect(JSON.parse(calls.at(-1)!.body!)).toMatchObject({ resumedFromSessionId: 's1' });

    const [sim] = await httpApi.listSimulations({});
    expect(sim.trainingLevel).toBeNull();
    const { levelLabel } = await import('../features/shared/labels');
    expect(levelLabel(sim.trainingLevel)).toBe('Not specified');
    expect(levelLabel('advanced')).toBe('Advanced');
  });
});

describe('sign-in while the free server is asleep', () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    vi.resetModules();
  });

  it('keeps trying until the server wakes, but not after a wrong password', async () => {
    vi.useFakeTimers();
    const replies: (() => Response)[] = [
      () => { throw new TypeError('network'); },
      () => new Response('waking', { status: 503 }),
      () => new Response(JSON.stringify({ detail: 'invalid credentials' }), { status: 401 }),
    ];
    const fetchMock = vi.fn(async () => replies.shift()!());
    vi.stubGlobal('fetch', fetchMock);
    const { httpApi } = await import('./httpApi');
    const result = expect(httpApi.login('a@example.test', 'pw')).rejects.toMatchObject({ status: 401 });
    await vi.advanceTimersByTimeAsync(10_000);
    await result;
    expect(fetchMock).toHaveBeenCalledTimes(3);
  });

  it('gives up after 90 seconds', async () => {
    vi.useFakeTimers();
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('network'); }));
    const { httpApi } = await import('./httpApi');
    const result = expect(httpApi.login('a@example.test', 'pw')).rejects.toMatchObject({ status: 0 });
    await vi.advanceTimersByTimeAsync(100_000);
    await result;
  });
});
