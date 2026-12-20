# Backend REST response shapes (`/api/v1`)

Companion to `README.md` section 3. JSON is camelCase; Python schemas in `Code/backend/app/schemas/*.py` are the source.
Times are ISO 8601 UTC strings, ids are UUID strings unless noted. `?` = may be absent; `| null` = always present.
Errors: `{ detail: string }` (FastAPI; 422 validation errors carry `detail: object[]`). No route returns a score.

```ts
// POST /auth/login {email, password}      POST /auth/refresh {refreshToken}
interface TokenOut { accessToken: string; refreshToken: string; tokenType: 'bearer'; expiresIn: number /* s */ }
// POST /auth/logout {refreshToken} -> 204, no body

// GET /me
interface MeOut { id: string; email: string; displayName: string; roles: Role[]; organisation: { id: string; name: string } }
type Role = 'trainee' | 'instructor' | 'content_manager' | 'org_admin';

// GET /simulations?q=&region=&category=&level=&limit=100&offset=0 -> SimulationSummary[]
interface SimulationSummary {
  id: string;                    // slug, not a UUID
  title: string;
  anatomicalRegion: string | null;
  procedureCategory: string | null;
  level: string | null;          // free text; UI shows unknown/missing as "Not specified"
  latestVersion: string | null;  // null = nothing published/visible
}
// GET /simulations/{id}
interface SimulationDetail extends SimulationSummary {
  description: string; hardware: string[]; interactionModes: string[]; limitations: string[]; versions: VersionOut[];
}
interface VersionOut {
  version: string;
  status: 'uploaded' | 'ingesting' | 'ready' | 'published' | 'failed';
  minRuntime: string | null;
  validationStatus: 'draft' | 'internal-review' | 'clinician-reviewed' | null;
  manifestSha256: string | null;
  error?: string | null;         // ingest failure reason
  procedure: ProcedureSummary | null;  // null = package has no procedure.json (or not ingested yet)
  createdAt: string;
  publishedAt: string | null;
}
// Built at ingest from the package's root `procedure.json` (listed in manifest.files), validated against
// procedure-definition.schema.json; an invalid procedure.json fails the version (status 'failed', error names it).
// Descriptive only: no scores, no thresholds.
interface ProcedureSummary {
  title: string;
  validationStatus: 'draft' | 'internal-review' | 'clinician-reviewed';
  disclaimer: string | null;
  steps: { id: string; title: string; goal: string }[];          // in order
  instruments: { id: string; name: string }[];
  metrics: { id: string; name: string; unit: string }[];
  errors: { id: string; name: string }[];
}

// GET /packages/{id}/{version}/manifest -> the exact signed bytes of package-manifest.schema.json (ETag = sha256)
// GET /packages/{id}/{version}/manifest.sig -> text/plain base64 Ed25519 signature
// GET /packages/objects/{sha256} -> application/octet-stream, Range supported (206)

// POST /sessions {simulationId, version, device: object, resumedFromSessionId?} -> 201 SessionOut
// GET /sessions?userId=&limit=50&offset=0 -> SessionOut[] (newest first; userId only for instructor/org_admin)
// POST /sessions/{id}/end {status: 'completed'|'aborted'|'interrupted', summary?: object} -> SessionOut
interface SessionOut {
  id: string;
  userId: string;
  simulationId: string;
  simulationVersion: string;
  device: Record<string, unknown>;   // web/shell send {kind: 'desktop'|'tablet'|...}
  status: 'created' | 'in_progress' | 'completed' | 'interrupted' | 'aborted';
  resumedFromId: string | null;      // request field is resumedFromSessionId; response field is resumedFromId
  createdAt: string;
  startedAt: string | null;          // first event batch
  endedAt: string | null;
  durationMs: number | null;
  summary: Record<string, unknown> | null;  // runtime's `ended` summary, stored verbatim
}
// GET /sessions/{id} (owner, or instructor/org_admin of the same org; non-owner reads audited `session.read`)
interface SessionDetail extends SessionOut { eventCount: number }

// POST /sessions/{id}/events {events: EventOut[] (<= 5000)} -> EventBatchResult (idempotent by seq)
interface EventBatchResult { accepted: number; duplicates: number; status: SessionOut['status'] }
// GET /sessions/{id}/events?limit=500(<=5000)&offset=0 -> EventOut[] ordered by seq
// (same access as detail; non-owner reads audited `session.events_read`)
interface EventOut { seq: number; t: number /* ms since start */; name: string; data: Record<string, unknown> }

// GET /app/latest?platform=&channel=stable (public) -> 404 if none configured
interface AppLatestOut { version: string; minSupported: string; notesUrl: string }

// ---- org_admin only, always scoped to the caller's organisation ----
// GET /admin/users?limit=200&offset=0 -> UserOut[] (by email)
// PATCH /admin/users/{id} {displayName?, roles?: Role[], isActive?: boolean} -> UserOut
//   409 when removing your own org_admin role or deactivating yourself; deactivation revokes refresh tokens
interface UserOut {
  id: string; email: string; displayName: string; roles: Role[]; isActive: boolean;
  createdAt: string; lastLoginAt: string | null;
}
// GET /admin/audit?action=&actorId=&limit=100&offset=0 -> AuditOut[] (newest first)
interface AuditOut {
  id: number; at: string; actorId: string | null; action: string;
  targetType: string | null; targetId: string | null; ip: string | null; details: Record<string, unknown>;
}
// GET /admin/system (never errors; each check reports; redis and workers are absent on a server without Redis)
interface SystemOut {
  database: Check; redis: Check;
  workers: Check & { workers?: string[] };   // celery worker names when ok
}
interface Check { ok: boolean; error?: string /* exception class name only */ }
// GET /admin/usage?since=YYYY-MM-DD -> UsageOut[] (per day x simulation version, newest first; worker aggregates every 15 min)
interface UsageOut {
  day: string /* YYYY-MM-DD */; simulationId: string; simulationVersion: string;
  sessionsTotal: number; sessionsCompleted: number; sessionsAborted: number; sessionsInterrupted: number;
  totalDurationMs: number;
}

// ---- content_manager only ----
// POST  /content/simulations {id, title, description?, anatomicalRegion?, procedureCategory?, level?,
//        hardware?, interactionModes?, limitations?} -> 201 { id: string }   (409 if id exists)
// PATCH /content/simulations/{id} {same fields, all optional except id} -> { id: string }
// PUT   /content/simulations/{id}/versions/{version}/package  body = zip (application/zip) -> 202 VersionOut
// POST  /content/simulations/{id}/versions/{version}/publish -> VersionOut (409 unless status is 'ready')
```
