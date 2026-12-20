# SurgiFlow app contracts

The single source of truth every part of the app codes against. Change here first, then in code.

```
app/
  contracts/   this folder: protocol, manifest schema, API shape, design tokens
  web/         React + TypeScript workstation UI (desktop shell content, tablet, mobile, management)
  desktop/     local application services (Node): Unity launcher, IPC server, package cache, crash recovery
  backend/     Python FastAPI + PostgreSQL + Redis + Celery (identity, catalogue, sessions, audit, content)
  pipeline/    Blender export add-on + package builder / verifier
Simulations/unity/SurgiFlowDST/Assets/SurgiFlow/Runtime/   Unity side: IPC client, package loader, subsystem seams, sim UI
```

## 1. Shell <-> Unity runtime IPC (protocol 1)

- Transport: TCP on `127.0.0.1` only, ephemeral port chosen by the shell. Newline-delimited JSON, one object per line,
  UTF-8, max 1 MiB per line.
- Launch: shell starts the Unity player with args `-sf-ipc-port <port> -sf-package-root <absolute path of <cache>/packages>` and env `SURGIFLOW_IPC_TOKEN=<32 random bytes, hex>`
  (one token per launch, never on the command line, never logged).
- First frame from Unity MUST be `hello` with the token. Shell compares in constant time; any other first frame,
  a wrong token, or no hello within 10 s -> close **that socket only** (any local process can connect, so a bad peer
  must not be able to end a session). If no valid hello arrives within 60 s of launch, or the runtime exits before one,
  report `handshake_failed` and kill the process. (Changed 2026-11-18, security pass; 10 s -> 60 s on 2026-12-16, cold starts on slower PCs.)
- Every frame: `{ "type": string, "seq": int (per-sender, monotonic), ... }`.

Unity -> shell

| type | fields |
|---|---|
| hello | token, protocol: 1, runtimeVersion |
| ready | simulationId, version |
| heartbeat | (none) - every 1 s |
| state | phase: loading\|running\|paused\|ending, elapsedMs |
| event | t (ms since start), name, data (object) - procedure events for the session record |
| checkpoint | state (object, opaque to shell) - for crash recovery, at most every 5 s |
| ended | status: completed\|aborted, summary (object) |
| error | code, message, fatal: bool |

Shell -> Unity

| type | fields |
|---|---|
| welcome | sessionId, simulation {id, version, packageDir, entry}, resumeFrom (checkpoint state or null), settings {quality, locale, reducedMotion} |
| pause / resume | (none) |
| terminate | reason: user\|shell-exit\|update |
| ping | (none) |

`welcome.simulation.packageDir` must be absolute and strictly inside `-sf-package-root` after normalisation, with no
symlink/junction between root and folder; otherwise Unity sends `error {code: "package_outside_root", fatal: true}` and
loads nothing. A release player without `-sf-package-root` refuses every package; Editor/development builds skip the check.
(S4-12, 2026-12-03. Still open: welcome does not prove the shell knows the token.)

Crash rules (shell): process exits with no `ended`, or no heartbeat for 5 s once `state: running` was received (60 s before that, loading blocks Unity) -> session `interrupted` (the shell records
`end: interrupted` in its outbox at once); keep last checkpoint. Offer "Resume from last checkpoint" or "End session".
Resume never reuses the crashed id: the UI creates a NEW session with `POST /sessions {..., resumedFromSessionId: <crashed id>}`
and launches it with `resumeFromSessionId`; the shell sends the crashed session's checkpoint as `welcome.resumeFrom` for
the new `sessionId` and stores new checkpoints/events under the new id. An interrupted session is never marked completed.

## 2. Simulation package

A package = one folder (or zip of it) with `manifest.json` at the root. Schema: `package-manifest.schema.json`.

- Every file is listed with `sha256` and `size`. Loader rejects the package if any hash or size mismatches, if a file
  is present that is not listed, or if a path escapes the folder (`..`, absolute, drive letters).
- The backend signs the manifest bytes (Ed25519) -> `manifest.sig` (base64). The shell verifies the signature against the
  bundled public key before use; Unity re-checks hashes before loading. Bundled key: `Code/app-core/config/package-signing-public.pem`
  (override: config `publicKeyFile` or env `SURGIFLOW_PUBLIC_KEY_FILE`); the private key never leaves the backend
  (`Code/backend/scripts/gen_signing_key.py`).
- Local cache is content-addressed: `<cache>/objects/<sha256>`; installed versions are `<cache>/packages/<id>/<version>/`
  made from those objects. Incremental update = download only objects whose sha256 is not already in the cache.
- An installed version folder contains **only** the listed files + `manifest.json` + `manifest.sig` (Unity rejects
  anything else). Shell bookkeeping lives outside it: `<cache>/installed/<id>/<version>.json`.
- A package may contain `procedure.json` at its root (kind `config`), the procedure as data
  (`procedure-definition.schema.json`). The backend validates it at ingest (invalid -> version `failed`, `error` names
  `procedure.json`), stores a summary and returns it as `versions[].procedure` in `GET /simulations/{id}` (`null` if
  absent). The backend's copy `Code/backend/app/procedure-definition.schema.json` must stay identical (test enforces it).
  The Unity step engine runs it; no procedure is hard-coded in the runtime.
- Unity loads a package only from inside the package root passed at launch (section 1); it re-checks hashes, unlisted
  files and links, but not the Ed25519 signature (the shell's job).
- 3D content from Blender ships as glTF 2.0 binary (`.glb`, metres, +Y up, applied transforms). Production builds may
  additionally ship Unity AssetBundles built from the same .glb; `entry` names whichever the runtime should load.
- `validation.status` is one of `draft | internal-review | clinician-reviewed`. The UI shows it verbatim; nothing is
  ever presented as "validated" unless status is `clinician-reviewed` with reviewer + date.

## 3. Backend REST API (`/api/v1`)

| method + path | purpose |
|---|---|
| POST /auth/login, POST /auth/refresh, POST /auth/logout | JWT access (15 min) + rotating refresh token |
| GET /me | profile, organisation, roles |
| GET /simulations?q=&region=&category=&level= | catalogue |
| GET /simulations/{id} | details incl. versions, hardware, interaction modes, limitations |
| GET /packages/{id}/{version}/manifest (+ /manifest.sig) | signed manifest |
| GET /packages/objects/{sha256} | content-addressed file download (supports Range) |
| POST /sessions | create session for {simulationId, version, device} |
| GET /sessions, GET /sessions/{id} | history / detail |
| POST /sessions/{id}/events | batch upload of recorded events (idempotent by seq) |
| GET /sessions/{id}/events?limit=&offset= | recorded events in seq order (owner or instructor/org_admin; non-owner reads audited) |
| POST /sessions/{id}/end | {status: completed\|aborted\|interrupted, summary} |
| GET /app/latest?platform=&channel= | public desktop update check -> {version, minSupported, notesUrl}; platform = `<process.platform>-<arch>` (e.g. win32-x64), channel defaults to `stable`; 404 if none configured |
| GET /admin/users, PATCH /admin/users/{id} | admin only |
| GET /admin/audit | audit log, admin only |
| GET /admin/system | health of db, redis, workers (only db on a server without Redis) |
| GET /admin/usage | session counts/durations per simulation (no scores), admin only |
| /content/* | upload + publish package versions, content_manager only |

`POST /sessions` also accepts optional `resumedFromSessionId` (crash recovery creates a new linked session).
Outside `/api/v1`: `GET /healthz` liveness (process only), `GET /readyz` readiness (DB + Redis; 503 when not ready or
shutting down; no auth, no details). Response shapes for every route: [api-responses.md](api-responses.md).
Load-balancing proposal: `Literature & Research/architecture/11-load-balancing.md`.

Roles: `trainee`, `instructor`, `content_manager`, `org_admin`. Every admin route is enforced server side.
Session status: `created | in_progress | completed | interrupted | aborted`.
Errors: `413` request body over 4 MiB (package upload excepted); `429` login rate-limited or account temporarily
locked (per IP and per account). Access tokens carry `iss`/`aud`; clients never decode them.

## 4b. Desktop shell -> web UI bridge (`window.surgiflow`)

Exposed by the desktop shell preload (context-isolated, no Node in the page). In a plain browser it is absent and the
web UI falls back to a clearly labelled mock. All methods return Promises; `on*` return an unsubscribe function.

```ts
interface SurgiFlowBridge {
  // Login hand-off: the web UI calls setSession after login and every token refresh, clear on logout.
  // The shell keeps the token in memory only (never on disk, never logged) and sends it as
  // `Authorization: Bearer` on package downloads and session sync. A 401 from the backend fires onAuthRequired.
  auth: {
    setSession(s: { accessToken: string; expiresAt: string /* ISO 8601 */ }): Promise<void>;
    clear(): Promise<void>;
    onAuthRequired(cb: () => void): () => void;
  };
  app: { version(): Promise<string>; checkForUpdate(): Promise<{ available: boolean; version?: string }> };
  runtime: { status(): Promise<{ installed: boolean; version?: string }> };
  readiness: {
    check(simulationId: string, version: string): Promise<{
      checks: { id: string; label: string; status: 'pass' | 'warn' | 'fail'; detail: string }[] }>;
  };
  packages: {
    list(): Promise<{ id: string; version: string; sizeBytes: number; installedAt: string }[]>;
    install(id: string, version: string): Promise<{ jobId: string }>;
    cancel(jobId: string): Promise<void>;
    onProgress(cb: (p: { jobId: string; id: string; version: string; bytesDone: number; bytesTotal: number;
      state: 'queued' | 'downloading' | 'verifying' | 'installed' | 'failed'; error?: string }) => void): () => void;
  };
  session: {
    // resumeFromSessionId: crash recovery; sessionId is a NEW session linked via resumedFromSessionId
    launch(a: { sessionId: string; simulationId: string; version: string; resumeFromSessionId?: string }): Promise<void>;
    pause(): Promise<void>; resume(): Promise<void>; terminate(): Promise<void>;
    onEvent(cb: (e:
      | { type: 'state'; phase: 'loading' | 'running' | 'paused' | 'ending'; elapsedMs: number }
      | { type: 'ended'; status: 'completed' | 'aborted'; summary: object }
      | { type: 'crashed'; hasCheckpoint: boolean }
      | { type: 'error'; code: string; message: string }) => void): () => void;
  };
}
```

## 4. Design tokens

`tokens.json` is the only place colours, type, spacing and radii are defined. `web/` turns it into CSS custom properties;
Unity turns it into USS variables. Two modes: `workspace` (light, off-white) and `surgical` (dark charcoal).
Never use colour alone for status: every status token is paired with an icon and a text label.
