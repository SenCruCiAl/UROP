import type {
  AuditEntry,
  Availability,
  Me,
  Role,
  SessionDetail,
  SessionStatus,
  SessionSummary,
  SimulationDetail,
  SimulationFilter,
  SimulationSummary,
  SystemStatus,
  UsageStats,
  User,
} from './types';
import { mockApi } from './mockApi';
import { httpApi } from './httpApi';

export { ApiError } from './errors';

export interface EndSessionInput {
  status: Extract<SessionStatus, 'completed' | 'aborted' | 'interrupted'>;
  summary: Record<string, unknown>;
}

/** The UI's view of the backend (contracts section 3). Implemented by mockApi and httpApi. */
export interface Api {
  login(email: string, password: string): Promise<Me>;
  logout(): Promise<void>;
  /** Restores an existing session; null when signed out. */
  me(): Promise<Me | null>;

  listSimulations(filter: SimulationFilter): Promise<SimulationSummary[]>;
  getSimulation(id: string): Promise<SimulationDetail>;

  createSession(input: { simulationId: string; version: string; device: string; resumedFromSessionId?: string }): Promise<SessionSummary>;
  listSessions(): Promise<SessionSummary[]>;
  getSession(id: string): Promise<SessionDetail>;
  endSession(id: string, input: EndSessionInput): Promise<SessionSummary>;

  // admin (enforced server side)
  listUsers(): Promise<User[]>;
  updateUser(id: string, patch: { roles?: Role[]; status?: User['status'] }): Promise<User>;
  listAudit(): Promise<AuditEntry[]>;
  systemStatus(): Promise<SystemStatus>;

  usageStats(): Promise<UsageStats>;
  // Not yet defined in contracts section 3: httpApi rejects this until the contract adds it.
  setAvailability(simulationId: string, availability: Availability): Promise<void>;
}

// The mock (any password, demo admin accounts) exists only in dev/test builds; production always talks to the backend.
// Exception: a public showcase build opts in explicitly with VITE_DEMO_SITE=true (fictional data only, no backend).
export const IS_DEMO_SITE = import.meta.env.VITE_DEMO_SITE === 'true';
export const IS_MOCK = (import.meta.env.DEV && import.meta.env.VITE_API_MODE !== 'http') || IS_DEMO_SITE;
export const api: Api = IS_MOCK ? mockApi : httpApi;
