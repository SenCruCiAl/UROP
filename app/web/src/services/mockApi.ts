// In-memory mock of the backend for the browser preview.
// URL switches: ?mockError=1 -> every non-auth call fails; ?mockEmpty=1 -> lists come back empty.
// Any non-empty password is accepted for the demo emails in mockData.ts (no real credentials exist).
import type { Api, EndSessionInput } from './api';
import { ApiError } from './errors';
import { AUDIT, SESSIONS, SIMULATIONS, USERS, asMe, demoEvents } from './mockData';
import type { Me, SessionDetail, SessionSummary, SimulationSummary, User } from './types';

const STORAGE_KEY = 'sf.mockUserId';

function flag(name: string): boolean {
  return typeof window !== 'undefined' && new URLSearchParams(window.location.search).get(name) === '1';
}

function delay(min = 250, max = 700): Promise<void> {
  return new Promise((r) => setTimeout(r, min + Math.random() * (max - min)));
}

async function call<T>(produce: () => T): Promise<T> {
  await delay();
  if (flag('mockError')) throw new ApiError(503, 'Simulated server error (mockError=1). Remove it from the URL to recover.');
  return produce();
}

function currentUser(): User {
  const id = sessionStorage.getItem(STORAGE_KEY);
  const u = USERS.find((x) => x.id === id);
  if (!u) throw new ApiError(401, 'Not signed in.');
  return u;
}

function requireRole(...roles: User['roles']): User {
  const u = currentUser();
  if (!u.roles.some((r) => roles.includes(r))) throw new ApiError(403, 'You do not have permission for this action.');
  return u;
}

function toSummary(s: SessionDetail): SessionSummary {
  return {
    id: s.id,
    simulationId: s.simulationId,
    simulationTitle: s.simulationTitle,
    version: s.version,
    device: s.device,
    status: s.status,
    startedAt: s.startedAt,
    endedAt: s.endedAt,
    durationMs: s.durationMs,
    ...(s.resumedFromSessionId ? { resumedFromSessionId: s.resumedFromSessionId } : {}),
  };
}

function toDetail(s: SessionDetail): SessionDetail {
  return { ...toSummary(s), events: structuredClone(s.events), eventCount: s.events.length, summary: s.summary ? { ...s.summary } : null, replaySupported: s.replaySupported };
}

function simSummary(d: (typeof SIMULATIONS)[number]): SimulationSummary {
  return {
    id: d.id,
    title: d.title,
    description: d.description,
    anatomicalRegion: d.anatomicalRegion,
    procedureCategory: d.procedureCategory,
    trainingLevel: d.trainingLevel,
    compatibility: [...d.compatibility],
    availability: d.availability,
    latestVersion: d.latestVersion,
    validation: { ...d.validation },
    estimatedMinutes: d.estimatedMinutes,
  };
}

let nextSession = 2000;

export const mockApi: Api = {
  async login(email, password) {
    await delay();
    const u = USERS.find((x) => x.email.toLowerCase() === email.trim().toLowerCase());
    if (!u || password.length === 0) throw new ApiError(401, 'Email or password is incorrect.');
    if (u.status === 'suspended') throw new ApiError(403, 'This account is suspended. Contact your organisation administrator.');
    sessionStorage.setItem(STORAGE_KEY, u.id);
    return asMe(u);
  },

  async logout() {
    await delay(100, 200);
    sessionStorage.removeItem(STORAGE_KEY);
  },

  async me(): Promise<Me | null> {
    await delay(100, 250);
    const id = sessionStorage.getItem(STORAGE_KEY);
    const u = USERS.find((x) => x.id === id && x.status === 'active');
    return u ? asMe(u) : null;
  },

  listSimulations: (filter) =>
    call(() => {
      if (flag('mockEmpty')) return [];
      const q = (filter.q ?? '').trim().toLowerCase();
      return SIMULATIONS.filter(
        (s) =>
          (!q || `${s.title} ${s.description} ${s.procedureCategory}`.toLowerCase().includes(q)) &&
          (!filter.region || s.anatomicalRegion === filter.region) &&
          (!filter.category || s.procedureCategory === filter.category) &&
          (!filter.level || s.trainingLevel === filter.level),
      ).map(simSummary);
    }),

  getSimulation: (id) =>
    call(() => {
      const s = SIMULATIONS.find((x) => x.id === id);
      if (!s) throw new ApiError(404, 'Simulation not found.');
      return structuredClone(s);
    }),

  createSession: (input) =>
    call(() => {
      const u = currentUser();
      const sim = SIMULATIONS.find((x) => x.id === input.simulationId);
      if (!sim) throw new ApiError(404, 'Simulation not found.');
      if (sim.availability !== 'available') throw new ApiError(409, 'This simulation is not available to your organisation.');
      const s: SessionDetail & { userId: string } = {
        id: `s-${nextSession++}`,
        userId: u.id,
        simulationId: sim.id,
        simulationTitle: sim.title,
        version: input.version,
        device: input.device,
        status: 'in_progress',
        startedAt: new Date().toISOString(),
        endedAt: null,
        durationMs: null,
        events: [],
        eventCount: 0,
        ...(input.resumedFromSessionId ? { resumedFromSessionId: input.resumedFromSessionId } : {}),
        summary: null,
        replaySupported: false,
      };
      SESSIONS.unshift(s);
      return toSummary(s);
    }),

  listSessions: () =>
    call(() => {
      if (flag('mockEmpty')) return [];
      const u = currentUser();
      return SESSIONS.filter((s) => s.userId === u.id).map(toSummary);
    }),

  getSession: (id) =>
    call(() => {
      const u = currentUser();
      const s = SESSIONS.find((x) => x.id === id && x.userId === u.id);
      if (!s) throw new ApiError(404, 'Session not found.');
      return toDetail(s);
    }),

  endSession: (id, input: EndSessionInput) =>
    call(() => {
      const s = SESSIONS.find((x) => x.id === id);
      if (!s) throw new ApiError(404, 'Session not found.');
      if (s.status !== 'in_progress' && s.status !== 'created') throw new ApiError(409, 'Session has already ended.');
      const durationMs = Date.now() - Date.parse(s.startedAt);
      s.status = input.status;
      s.endedAt = new Date().toISOString();
      s.durationMs = durationMs;
      // mock stand-in for events the desktop shell would have uploaded (POST /sessions/{id}/events)
      s.events = demoEvents(durationMs, input.status);
      s.summary = null;
      return toSummary(s);
    }),

  listUsers: () =>
    call(() => {
      requireRole('org_admin');
      return flag('mockEmpty') ? [] : USERS.map((u) => ({ ...u }));
    }),

  updateUser: (id, patch) =>
    call(() => {
      const me = requireRole('org_admin');
      const u = USERS.find((x) => x.id === id);
      if (!u) throw new ApiError(404, 'User not found.');
      if (u.id === me.id && patch.roles && !patch.roles.includes('org_admin')) {
        throw new ApiError(409, 'You cannot remove your own administrator role.');
      }
      if (patch.roles) u.roles = [...patch.roles];
      if (patch.status) u.status = patch.status;
      AUDIT.unshift({
        id: `a-${Date.now()}`,
        at: new Date().toISOString(),
        actor: me.name,
        action: patch.roles ? 'user.roles_changed' : `user.${patch.status ?? 'updated'}`,
        target: u.name,
      });
      return { ...u };
    }),

  listAudit: () =>
    call(() => {
      requireRole('org_admin');
      return flag('mockEmpty') ? [] : AUDIT.map((a) => ({ ...a }));
    }),

  systemStatus: () =>
    call(() => {
      requireRole('org_admin');
      return {
        checkedAt: new Date().toISOString(),
        components: [
          { id: 'db' as const, label: 'Database (PostgreSQL)', status: 'ok' as const, detail: 'Responding (mock)' },
          { id: 'redis' as const, label: 'Cache / queue (Redis)', status: 'ok' as const, detail: 'Responding (mock)' },
          { id: 'workers' as const, label: 'Background workers (Celery)', status: 'degraded' as const, detail: '1 of 2 workers responding (mock)' },
        ],
      };
    }),

  usageStats: () =>
    call(() => {
      requireRole('org_admin');
      const ended = SESSIONS.filter((s) => s.durationMs !== null);
      return {
        periodLabel: 'All recorded sessions (mock)',
        activeUsers: new Set(SESSIONS.map((s) => s.userId)).size,
        sessions: SESSIONS.length,
        completed: SESSIONS.filter((s) => s.status === 'completed').length,
        interrupted: SESSIONS.filter((s) => s.status === 'interrupted').length,
        aborted: SESSIONS.filter((s) => s.status === 'aborted').length,
        totalDurationMs: ended.reduce((n, s) => n + (s.durationMs ?? 0), 0),
      };
    }),

  setAvailability: (simulationId, availability) =>
    call(() => {
      requireRole('org_admin', 'content_manager');
      const s = SIMULATIONS.find((x) => x.id === simulationId);
      if (!s) throw new ApiError(404, 'Simulation not found.');
      s.availability = availability;
    }),
};
