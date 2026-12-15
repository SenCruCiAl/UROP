// Domain types shared by api / mockApi / httpApi. Mirrors Code/contracts/README.md section 3.

export type Role = 'trainee' | 'instructor' | 'content_manager' | 'org_admin';
export const ALL_ROLES: Role[] = ['trainee', 'instructor', 'content_manager', 'org_admin'];

export type ValidationStatus = 'draft' | 'internal-review' | 'clinician-reviewed';
export type SessionStatus = 'created' | 'in_progress' | 'completed' | 'interrupted' | 'aborted';
export type TrainingLevel = 'foundation' | 'intermediate' | 'advanced';
export type Compatibility = 'desktop' | 'tablet' | 'headset';
export type Availability = 'available' | 'restricted' | 'unavailable';

export interface Organisation {
  id: string;
  name: string;
}

export interface User {
  id: string;
  name: string;
  email: string;
  roles: Role[];
  status: 'active' | 'suspended';
  lastActiveAt: string | null;
}

export interface Me extends User {
  organisation: Organisation;
}

export interface Validation {
  status: ValidationStatus;
  reviewedBy?: string;
  date?: string;
  notes?: string;
}

export interface SimulationSummary {
  id: string;
  title: string;
  description: string;
  anatomicalRegion: string;
  procedureCategory: string;
  /** null when the backend has no level or one the UI does not know; shown as "Not specified". */
  trainingLevel: TrainingLevel | null;
  compatibility: Compatibility[];
  availability: Availability;
  latestVersion: string;
  validation: Validation;
  estimatedMinutes: number | null;
}

/** Summary of the package's procedure.json (contracts/api-responses.md ProcedureSummary). Descriptive only. */
export interface ProcedureSummary {
  title: string;
  validationStatus: ValidationStatus;
  disclaimer: string | null;
  steps: { id: string; title: string; goal: string }[];
  instruments: { id: string; name: string }[];
  metrics: { id: string; name: string; unit: string }[];
  errors: { id: string; name: string }[];
}

export interface SimulationVersion {
  version: string;
  procedure?: ProcedureSummary | null;
  releasedAt: string;
  minRuntime: string;
  sizeBytes: number;
  validation: Validation;
  changelog: string;
}

export interface RequiredAsset {
  path: string;
  kind: 'model' | 'texture' | 'environment' | 'animation' | 'config' | 'assetbundle' | 'other';
  sizeBytes: number;
}

export interface SimulationDetail extends SimulationSummary {
  coverage: string[];
  hardware: string[];
  interactionModes: string[];
  limitations: string[];
  assets: RequiredAsset[];
  versions: SimulationVersion[];
  /** Procedure of the latest published version (else the newest visible one); null/absent = none. */
  procedure?: ProcedureSummary | null;
}

export interface SimulationFilter {
  q?: string;
  region?: string;
  category?: string;
  level?: TrainingLevel | '';
}

export interface SessionSummary {
  id: string;
  simulationId: string;
  simulationTitle: string;
  version: string;
  device: string;
  status: SessionStatus;
  startedAt: string;
  endedAt: string | null;
  durationMs: number | null;
  /** Set when this session was created to resume an interrupted one (crash recovery). */
  resumedFromSessionId?: string;
}

export interface SessionEvent {
  seq: number;
  /** ms since session start */
  t: number;
  name: string;
  data: Record<string, unknown>;
}

export interface SessionDetail extends SessionSummary {
  events: SessionEvent[];
  /** Total recorded on the server; may exceed events.length if the list was capped. */
  eventCount: number;
  /** Summary object as reported by the runtime in the `ended` frame; null if none was recorded. */
  summary: Record<string, string | number | boolean> | null;
  replaySupported: boolean;
}

export interface AuditEntry {
  id: string;
  at: string;
  actor: string;
  action: string;
  target: string;
}

export interface SystemComponent {
  id: 'db' | 'redis' | 'workers';
  label: string;
  status: 'ok' | 'degraded' | 'down';
  detail: string;
}

export interface SystemStatus {
  checkedAt: string;
  components: SystemComponent[];
}

export interface UsageStats {
  periodLabel: string;
  /** null: the backend's usage aggregate has no per-user count. */
  activeUsers: number | null;
  sessions: number;
  completed: number;
  interrupted: number;
  aborted: number;
  totalDurationMs: number;
}
