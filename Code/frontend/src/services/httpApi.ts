// Skeleton client for the real backend (contracts section 3, /api/v1).
// JWT: short-lived access token kept in memory; rotating refresh token.
// Response shapes: Code/contracts/api-responses.md.
import type { Api } from './api';
import { ApiError } from './errors';
import { getBridge, syncDesktopSession } from './bridge';
import type {
  AuditEntry,
  Compatibility,
  Me,
  ProcedureSummary,
  RequiredAsset,
  Role,
  SessionDetail,
  SessionEvent,
  SessionStatus,
  SimulationDetail,
  SimulationSummary,
  SystemComponent,
  SystemStatus,
  TrainingLevel,
  UsageStats,
  User,
  ValidationStatus,
} from './types';

const BASE = `${(import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')}/api/v1`;
const REFRESH_KEY = 'sf.refresh';

let accessToken: string | null = null;
let refreshToken: string | null = null;
let refreshing: Promise<boolean> | null = null;

// Desktop shell: refresh token in memory only (a reload means signing in again). Plain browser:
// shortcut: also kept in sessionStorage (readable by page scripts) so reloads survive; move to an httpOnly cookie once the backend sets one.
const persistRefresh = () => getBridge().kind !== 'desktop';
const getRefresh = () => refreshToken ?? (persistRefresh() ? sessionStorage.getItem(REFRESH_KEY) : null);
type Tokens = { accessToken: string; refreshToken: string; expiresIn: number };

function setTokens(t: Tokens | null) {
  accessToken = t?.accessToken ?? null;
  refreshToken = t?.refreshToken ?? null;
  syncDesktopSession(t); // BUG-001: desktop services need the session for downloads + sync
  if (t && persistRefresh()) sessionStorage.setItem(REFRESH_KEY, t.refreshToken);
  else sessionStorage.removeItem(REFRESH_KEY);
}

async function errorFrom(res: Response): Promise<ApiError> {
  let message = `Request failed (${res.status})`;
  try {
    const body: unknown = await res.json();
    if (body && typeof body === 'object' && 'detail' in body && typeof body.detail === 'string') message = body.detail;
  } catch {
    // non-JSON error body: keep the generic message
  }
  return new ApiError(res.status, message);
}

function refresh(): Promise<boolean> {
  const token = getRefresh();
  if (!token) return Promise.resolve(false);
  // single-flight: concurrent 401s share one refresh (the token rotates, so a second call would fail)
  refreshing ??= fetch(`${BASE}/auth/refresh`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refreshToken: token }),
  })
    .then(async (res) => {
      if (!res.ok) {
        setTokens(null);
        return false;
      }
      setTokens((await res.json()) as Tokens);
      return true;
    })
    .catch(() => false)
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

async function request<T>(method: string, path: string, body?: unknown, retry = true): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch {
    throw new ApiError(0, 'Cannot reach the SurgiFlow server. Check your connection.');
  }
  if (res.status === 401 && retry && (await refresh())) return request<T>(method, path, body, false);
  if (!res.ok) throw await errorFrom(res);
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

// ---- backend JSON (Code/contracts/api-responses.md) -> UI types. The UI types were written against the mock;
// these adapters keep the screens unchanged.
// Unknowns get conservative values: validation defaults to 'draft' (never over-claims), sizes/estimates unknown.
type BeMe = { id: string; email: string; displayName: string; roles: Role[]; organisation: { id: string; name: string } };
type BeSimSummary = { id: string; title: string; anatomicalRegion: string | null; procedureCategory: string | null; level: string | null; latestVersion: string | null };
type BeVersion = { version: string; status: string; minRuntime: string | null; validationStatus: ValidationStatus | null; procedure?: ProcedureSummary | null; createdAt: string; publishedAt: string | null };
type BeSimDetail = BeSimSummary & { description: string; hardware: string[]; interactionModes: string[]; limitations: string[]; versions: BeVersion[] };
type BeSession = { id: string; simulationId: string; simulationVersion: string; device: Record<string, unknown>; status: SessionStatus; createdAt: string; startedAt: string | null; endedAt: string | null; durationMs: number | null; summary: Record<string, string | number | boolean> | null; resumedFromId: string | null; eventCount?: number };
type BeUser = { id: string; email: string; displayName: string; roles: Role[]; isActive: boolean; lastLoginAt: string | null };
type BeAudit = { id: number; at: string; actorId: string | null; action: string; targetType: string | null; targetId: string | null };
type BeCheck = { ok: boolean; error?: string; workers?: string[] };
type BeUsage = { day: string; sessionsTotal: number; sessionsCompleted: number; sessionsAborted: number; sessionsInterrupted: number; totalDurationMs: number };

const COMPAT: Compatibility[] = ['desktop', 'tablet', 'headset'];
const LEVELS: Record<TrainingLevel, true> = { foundation: true, intermediate: true, advanced: true };
const toMe = (m: BeMe): Me => ({ id: m.id, email: m.email, name: m.displayName, roles: m.roles, status: 'active', lastActiveAt: null, organisation: m.organisation });
const toSummary = (x: BeSimSummary, validation: ValidationStatus = 'draft', hardware: string[] = []): SimulationSummary => ({
  id: x.id, title: x.title, description: '', anatomicalRegion: x.anatomicalRegion ?? '', procedureCategory: x.procedureCategory ?? '',
  trainingLevel: x.level && Object.hasOwn(LEVELS, x.level) ? (x.level as TrainingLevel) : null, compatibility: hardware.filter((h): h is Compatibility => COMPAT.includes(h as Compatibility)),
  availability: x.latestVersion ? 'available' : 'unavailable', latestVersion: x.latestVersion ?? '', validation: { status: validation }, estimatedMinutes: null,
});
const toDetail = (x: BeSimDetail): SimulationDetail => ({
  ...toSummary(x, x.versions.find((v) => v.version === x.latestVersion)?.validationStatus ?? 'draft', x.hardware),
  description: x.description, coverage: [], hardware: x.hardware, interactionModes: x.interactionModes, limitations: x.limitations, assets: [],
  versions: x.versions.map((v) => ({ version: v.version, releasedAt: v.publishedAt ?? v.createdAt, minRuntime: v.minRuntime ?? '', sizeBytes: 0, validation: { status: v.validationStatus ?? 'draft' }, changelog: '', procedure: v.procedure ?? null })),
  // versions arrive newest first; content managers also see unpublished ones
  procedure: (x.versions.find((v) => v.version === x.latestVersion) ?? x.versions[0])?.procedure ?? null,
});
const toSession = (x: BeSession): SessionDetail => ({
  id: x.id, simulationId: x.simulationId, simulationTitle: x.simulationId, version: x.simulationVersion,
  device: typeof x.device?.kind === 'string' ? x.device.kind : '', status: x.status, startedAt: x.startedAt ?? x.createdAt,
  endedAt: x.endedAt, durationMs: x.durationMs, events: [], eventCount: x.eventCount ?? 0, summary: x.summary, replaySupported: false,
  ...(x.resumedFromId ? { resumedFromSessionId: x.resumedFromId } : {}),
});
const toUser = (u: BeUser): User => ({ id: u.id, name: u.displayName, email: u.email, roles: u.roles, status: u.isActive ? 'active' : 'suspended', lastActiveAt: u.lastLoginAt });
const SYSTEM: [SystemComponent['id'], 'database' | 'redis' | 'workers', string][] = [['db', 'database', 'Database'], ['redis', 'redis', 'Redis'], ['workers', 'workers', 'Background workers']];
const toSystem = (x: Record<string, BeCheck>): SystemStatus => ({
  checkedAt: new Date().toISOString(),
  // a server without Redis and workers does not list them
  components: SYSTEM.filter(([, key]) => key in x).map(([id, key, label]) => {
    const c = x[key];
    return { id, label, status: c?.ok ? 'ok' : 'down', detail: c?.ok ? (c.workers?.length ? `Responding: ${c.workers.join(', ')}` : 'Responding') : `Not responding${c?.error ? ` (${c.error})` : ''}` };
  }),
});
const toUsage = (rows: BeUsage[]): UsageStats => {
  const sum = (k: keyof Omit<BeUsage, 'day'>) => rows.reduce((n, r) => n + r[k], 0);
  const days = rows.map((r) => r.day).sort();
  return {
    periodLabel: days.length ? `Daily totals ${days[0]} to ${days.at(-1)}` : 'No sessions recorded yet',
    activeUsers: null, sessions: sum('sessionsTotal'), completed: sum('sessionsCompleted'), interrupted: sum('sessionsInterrupted'),
    aborted: sum('sessionsAborted'), totalDurationMs: sum('totalDurationMs'),
  };
};
// shortcut: one page of up to 5000 events (the backend max); the review shows eventCount so a cap is visible. Page if sessions grow past that.
const EVENTS_PAGE = 5000;
// Sessions carry only simulationId; titles come from the catalogue the caller can see (falls back to the id).
const withTitles = async (sessions: SessionDetail[]): Promise<SessionDetail[]> => {
  const sims = await request<BeSimSummary[]>('GET', '/simulations').catch(() => [] as BeSimSummary[]);
  const titles = new Map(sims.map((x) => [x.id, x.title]));
  return sessions.map((x) => ({ ...x, simulationTitle: titles.get(x.simulationId) ?? x.simulationId }));
};

const notInContract = (name: string) => () =>
  Promise.reject(new ApiError(501, `${name} is not yet defined in the API contract (Code/contracts/README.md section 3).`));

const qs = (params: Record<string, string | undefined>) => {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v) p.set(k, v);
  const s = p.toString();
  return s ? `?${s}` : '';
};

// Free hosting puts an unused server to sleep; waking it takes about a minute.
const asleep = (e: unknown) => e instanceof ApiError && [0, 502, 503, 504].includes(e.status);

export const httpApi: Api = {
  async login(email, password) {
    const signIn = () => request<Tokens>('POST', '/auth/login', { email, password }, false);
    const giveUpAt = Date.now() + 90_000;
    let tokens: Tokens | undefined;
    while (!tokens) {
      try {
        tokens = await signIn();
      } catch (e) {
        if (!asleep(e) || !navigator.onLine || Date.now() > giveUpAt) throw e;
        await new Promise((r) => setTimeout(r, 3000));
      }
    }
    setTokens(tokens);
    return toMe(await request<BeMe>('GET', '/me'));
  },
  async logout() {
    const token = getRefresh();
    try {
      if (token) await request<void>('POST', '/auth/logout', { refreshToken: token }, false);
    } finally {
      setTokens(null);
    }
  },
  async me() {
    if (!accessToken && !(await refresh())) return null;
    return toMe(await request<BeMe>('GET', '/me'));
  },
  listSimulations: async (f) =>
    (await request<BeSimSummary[]>('GET', `/simulations${qs({ q: f.q, region: f.region, category: f.category, level: f.level || undefined })}`)).map((x) => toSummary(x)),
  async getSimulation(id) {
    const d = toDetail(await request<BeSimDetail>('GET', `/simulations/${encodeURIComponent(id)}`));
    if (!d.latestVersion) return d;
    // Package files come from the signed manifest; if it can't be read the list stays empty (never invented).
    const m = await request<{ files: { path: string; kind: RequiredAsset['kind']; size: number }[] }>(
      'GET', `/packages/${encodeURIComponent(id)}/${encodeURIComponent(d.latestVersion)}/manifest`).catch(() => null);
    if (!m) return d;
    const assets = m.files.map((f) => ({ path: f.path, kind: f.kind, sizeBytes: f.size }));
    const total = assets.reduce((n, f) => n + f.sizeBytes, 0);
    return { ...d, assets, versions: d.versions.map((v) => (v.version === d.latestVersion ? { ...v, sizeBytes: total } : v)) };
  },
  createSession: async ({ device, ...rest }) => toSession(await request<BeSession>('POST', '/sessions', { ...rest, device: { kind: device } })),
  listSessions: async () => withTitles((await request<BeSession[]>('GET', '/sessions')).map(toSession)),
  async getSession(id) {
    const path = `/sessions/${encodeURIComponent(id)}`;
    const [s, events] = await Promise.all([request<BeSession>('GET', path), request<SessionEvent[]>('GET', `${path}/events?limit=${EVENTS_PAGE}`)]);
    return { ...(await withTitles([toSession(s)]))[0], events };
  },
  endSession: async (id, input) => toSession(await request<BeSession>('POST', `/sessions/${encodeURIComponent(id)}/end`, input)),
  listUsers: async () => (await request<BeUser[]>('GET', '/admin/users')).map(toUser),
  updateUser: async (id, { status, roles }) =>
    toUser(await request<BeUser>('PATCH', `/admin/users/${encodeURIComponent(id)}`, { ...(status && { isActive: status === 'active' }), ...(roles && { roles }) })),
  async listAudit() {
    const [rows, users] = await Promise.all([request<BeAudit[]>('GET', '/admin/audit'), request<BeUser[]>('GET', '/admin/users')]);
    const names = new Map(users.map((u) => [u.id, u.displayName]));
    return rows.map((a): AuditEntry => ({
      id: String(a.id), at: a.at, action: a.action,
      actor: a.actorId ? names.get(a.actorId) ?? a.actorId : 'System',
      target: [a.targetType, a.targetId].filter(Boolean).join(' ') || '—',
    }));
  },
  systemStatus: async () => toSystem(await request<Record<string, BeCheck>>('GET', '/admin/system')),
  usageStats: async () => toUsage(await request<BeUsage[]>('GET', '/admin/usage')),
  setAvailability: notInContract('Changing simulation availability'),
};
