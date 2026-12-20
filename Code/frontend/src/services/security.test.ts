// Security regressions (S3): mock backend / simulated bridge must be unreachable in production builds,
// and the desktop shell must never get the refresh token written to web storage.
import { afterEach, describe, expect, it, vi } from 'vitest';

const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200, headers: { 'content-type': 'application/json' } });

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.resetModules();
  sessionStorage.clear();
  window.history.replaceState(null, '', '/');
  delete (window as unknown as { surgiflow?: unknown }).surgiflow;
});

describe('production build', () => {
  it('never uses the mock API, even without VITE_API_MODE', async () => {
    vi.stubEnv('DEV', false);
    vi.stubEnv('VITE_API_MODE', '');
    const { api, IS_MOCK } = await import('./api');
    const { httpApi } = await import('./httpApi');
    expect(IS_MOCK).toBe(false);
    expect(api).toBe(httpApi);
  });

  it('uses the mock API only when the public demo site is opted in', async () => {
    vi.stubEnv('DEV', false);
    vi.stubEnv('VITE_DEMO_SITE', 'true');
    const { api, IS_MOCK } = await import('./api');
    const { mockApi } = await import('./mockApi');
    expect(IS_MOCK).toBe(true);
    expect(api).toBe(mockApi);
  });

  it('ignores ?mockBridge=sim', async () => {
    vi.stubEnv('DEV', false);
    window.history.replaceState(null, '', '/?mockBridge=sim');
    const { getBridge } = await import('./bridge');
    expect(getBridge().kind).toBe('unavailable');
  });
});

describe('desktop refresh token', () => {
  it('is kept in memory, not sessionStorage, when running in the shell', async () => {
    (window as unknown as { surgiflow: unknown }).surgiflow = {
      auth: { setSession: vi.fn().mockResolvedValue(undefined), clear: vi.fn().mockResolvedValue(undefined), onAuthRequired: () => () => undefined },
    };
    const fetchMock = vi.fn(async (url: string) =>
      String(url).endsWith('/auth/login') ? json({ accessToken: 'tok', refreshToken: 'ref-secret', expiresIn: 900 }) : json({ id: 'u1' }),
    );
    vi.stubGlobal('fetch', fetchMock);
    const { httpApi } = await import('./httpApi');

    await httpApi.login('a@example.test', 'pw');
    expect(JSON.stringify({ ...sessionStorage })).not.toContain('ref-secret');
    expect(JSON.stringify({ ...localStorage })).not.toContain('ref-secret');

    await httpApi.logout(); // memory copy still works for the logout call
    const logoutCall = fetchMock.mock.calls.find(([u]) => String(u).endsWith('/auth/logout')) as unknown as [string, RequestInit];
    expect(JSON.parse(String(logoutCall[1].body))).toEqual({ refreshToken: 'ref-secret' });
  });
});
