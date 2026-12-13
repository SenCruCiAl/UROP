# CONTEXT: SurgiFlow app (single source of truth)

Read this first, then `CLAUDE.md`, then `app/contracts/README.md`. Knowledge base: Obsidian vault
`C:\Users\hp\Desktop\Projects\Oreo\vault\Claude-KB\` (semantic search: `tools/kb`, see below).

**Standing rule (user, 2026-11-18):** after every completed task, write or update the relevant Claude-KB note AND
update this file.

## The user's instructions (still in force)

- Build SurgiFlow as one branded professional app for **interactive surgical simulation** (not just an anatomy viewer).
  Doctors never install Unity, Blender or Python.
- Stack: Blender (asset production, dev-only, never bundled) -> Unity (packaged simulation runtime) | Electron shell +
  React/TypeScript workstation UI | Python FastAPI + PostgreSQL + Redis + Celery backend | SOFA to be evaluated for soft
  tissue | Docker + cloud. Desktop-first, local simulation, cloud for accounts/session sync, versioned asset packages.
- Content strategy: small installer, downloadable signed simulation packages, content-addressed cache, background
  downloads, integrity checks, offline use of authorised packages, incremental updates.
- Keep rendering, rigid-body, biomechanics, haptics and procedure logic as separate subsystems.
  Unity physics is not a tissue model.
- **Do not write surgical simulation algorithms** until the user specifies procedures and interactions.
- Don't change the architecture without flagging it first. If something fails twice, stop and report.
- Never fabricate results or imply a simulation score proves clinical competence. Never show status by colour alone.
- UI: restrained enterprise medical workstation (inspired by NHS DS, IBM Carbon, Material 3, not imitating anyone).
  Light "workspace" mode for the app, dark "surgical" mode while a simulation runs; the simulation gets ~75-85% of the screen.
- The user has **no Unity subscription** (Unity Personal). Licensing for commercial redistribution must be checked.
- Installs/downloads: **allowed** (user, 2026-11-18, second session). Use `uv` for Python, not pip.
- Repo rules (CLAUDE.md): never delete (move to `_to_delete/`), never touch GitHub, local commits only on request,
  no Claude co-author lines in commits.

## Known conflicts with the original prompts (CONTEXT wins; listed for the user)

1. Prompt 2 recommended MUI; the web UI uses custom CSS-module components on design tokens (fewer dependencies).
2. Prompts 1-2 call for mobile/tablet apps; only responsive web layouts exist so far.
3. Unity Personal is probably not licensed for a medical training product (likely Unity Industry): unverified, open.
4. `CLAUDE.md` still says "Unity only / setup only / never write outside UROP": stale vs. the user's current instructions
   (the Claude-KB folder lives outside UROP by the user's request).

## Dev environment (verified 2026-11-18)

| Tool | Version | Path / note |
|---|---|---|
| Node.js | v24.21.0 (LTS "Krypton", still supported; v26 is now Active LTS) | `C:\Users\hp\AppData\Local\Programs\node-v24.21.0-win-x64` |
| npm | 11.19.0 | warns that esbuild's postinstall is not in `allowScripts`; builds still work |
| Electron | **45.3.4** (exact pin, devDependency in `app/desktop`) | `app/desktop/node_modules/electron` |
| Blender | **5.2.3 LTS** (dev tool only, never bundled) | `C:\Program Files\Blender Foundation\Blender 5.2\blender.exe` (not on PATH) |
| uv | 0.13.9 | `%LOCALAPPDATA%\Microsoft\WinGet\Packages\astral-sh.uv_...\uv.exe` (new shells have it on PATH) |
| Python (backend venv) | 3.12 via uv | `app/backend/.venv` (system Python is 3.14) |
| Unity Editor | 6000.6.4f1 | **licence not activated**: batchmode fails "No valid Unity Editor license found" |

## What exists

| Path | What |
|---|---|
| `app/contracts/` | Shared contract: IPC protocol, package manifest schema, REST API (+ `/app/latest`), `window.surgiflow` bridge (+ `auth`), design tokens |
| `docs/app/` | ADRs, biomechanics/SOFA evaluation, UI Toolkit vs uGUI, wireframes, nav flows, design system, Blender pipeline, pending setup |
| `app/web/` | React + TS UI: all screens, responsive, management workspace, mock API + mock bridge, real `httpApi` |
| `app/backend/` | FastAPI backend, Alembic, Celery, docker-compose; dev signing key in `.secrets/` (gitignored) |
| `app/desktop/` | Electron shell + Node local services (IPC, Unity launcher, crash recovery, package cache, downloader, offline sync, auth session, updater); bundled dev public key `config/package-signing-public.pem` |
| `app/pipeline/` | Blender 5.2 export add-on + packager / verifier / diff |
| `unity/.../SurgiFlow/Runtime/` | Unity IPC client, SessionHost, SessionCheckpoint, PackageVerifier, subsystem interfaces, UI Toolkit surgical shell |
| `tools/kb/` | Local semantic index over Claude-KB (fastembed bge-small + SQLite) |
| `docs/images/shell-first-launch.png` | First Electron shell launch (login screen) |

## Verification status (lead re-ran everything, 2026-11-18)

| Check | Command | Result |
|---|---|---|
| Web build | `cd app/web && npm run build` | pass (tsc clean, vite build) |
| Web tests | `cd app/web && npx vitest run` | **13/13 pass** (5 files) |
| Desktop tests | `cd app/desktop && node --test "test/*.test.mjs"` | **52/52 pass** |
| Backend tests | `cd app/backend && .venv/Scripts/python -m pytest -q` | **91/91 pass** (incl. API + security tests, SQLite); pip-audit: no known vulnerabilities |
| Pipeline tests | `python -m pytest app/pipeline -q` (system Python) | 28 pass, 2 skipped (symlink tests on Windows) |
| KB tests | `cd tools/kb && uv run pytest -q` | 3/3 pass |
| Electron | `cd app/desktop && npx electron --version` | v45.3.4 |
| Blender | `"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --version` | 5.2.3 LTS; add-on registers headless (`REGISTER_OK`) |
| Shell launch | `cd app/desktop && npx electron shell/main.mjs` | pass: loads `app://surgiflow/login`, `window.surgiflow` present |
| Unity EditMode | batchmode | **blocked by licence**; outside-Unity dotnet harness (temporary scratchpad `run2`, lost on reboot, stubs for JsonUtility/Debug): 70/70 |
| npm audit | `cd app/web && npm audit --omit=dev` | prod: 0 (react-router-dom 7.18.5); dev: 5 high, all picomatch, no patch published yet |

## Bugs

| ID | Bug | Status | Root cause -> fix | Verified by |
|---|---|---|---|---|
| BUG-001 | Web UI couldn't hand its login session to desktop services; downloads/sync unauthenticated | **fixed** | Bridge had no `auth` namespace -> `auth.setSession/clear/onAuthRequired` in contract, preload, main, services (token in memory only); 401 -> auth-required; `httpApi.setTokens` calls `syncDesktopSession` | `app/desktop/test/auth.test.mjs` (3), `app/web/src/services/httpApi.test.ts` (fails without the fix, passes with it) |
| BUG-002 | Updater called `/app/latest`, which didn't exist | **fixed** | Route missing -> public `GET /api/v1/app/latest?platform=&channel=` (config `SF_APP_RELEASES`); updater calls it | backend `test_app_latest_is_public_and_configurable`, desktop updater test |
| BUG-003 | No Ed25519 public key bundled; every package install refused | **fixed (dev key)** | No key flow -> `gen_signing_key.py` writes private key to `app/backend/.secrets/` (gitignored), public key to `app/desktop/config/`; loader order: config > env > bundled | `app/desktop/test/signing-roundtrip.test.mjs`: Python packager + backend signer -> Node install; tampered manifest rejected |
| BUG-004 | Unity elapsed time reset to 0 after crash recovery | **fixed, Unity Editor run pending** | Checkpoint carried only module state -> `SessionCheckpoint` wraps `{elapsedMs, module}`, backward compatible | `SessionCheckpointTests` 8/8 via dotnet outside Unity; re-run in Editor after licence activation |

Open, not yet bugs (todo): Unity resume can lose up to 5 s of elapsed time (checkpoint interval); the backend needs
`SF_SIGNING_KEY_PATH=.secrets/manifest_signing_key.pem` set to sign; the dev keypair is **dev only**: production needs a
KMS/HSM-held key; dev-only npm audit findings (vitest/tinypool, 2 critical + 4 high + 1 moderate) need a vitest 3->4
major upgrade (done: vitest 4.1.12, vite 6.4.6); the empty `app/web/src/features/library/` folder can go to `_to_delete/`.

## Security pass (2026-11-18): see `docs/app/09-security-review.md`

Fixed: 2 Critical (production web build accepted any password via the mock API; every shell bridge call was rejected
because `app://` origin is `"null"`), 9 High (refresh token storage, mock flags in prod, http token leak, 49 backend
dependency advisories, zip bomb, JWT claims, per-account lockout, package symlink escape, `.installed.json` broke Unity
verification) and ~20 Medium/Low, each with a fail-before/pass-after test. Contract updated: bad hello closes only that
socket; installed folders hold only listed files + manifest; 413/429 errors.
**Consequence:** a production web build has no mock data; the shell build needs `VITE_API_BASE_URL` at build time and a
running backend. For demos without a backend use `cd app/web && npm run dev` (mock).
Open (tracked in 09): Unity trusts the package folder it is told (S4-12), glTF external URIs (S4-11, with glTFast),
Electron fuses (installer step), mutable audit log, proxy IP trust, JWT key rotation, sliding refresh tokens,
`/admin/usage` not implemented in `httpApi` for content managers.

## End-to-end run (2026-11-19): see `tools/e2e/README.md`

**Passes 27/27** (`node tools/e2e/run-e2e.mjs`, re-run by lead): Docker backend (Postgres, Redis, API, Celery worker;
port 8010) -> Blender 5.2.3 headless exports a placeholder cube via our add-on -> packaged + verified -> uploaded,
ingested and signed by the worker -> real Electron shell (web built with `VITE_API_BASE_URL=http://127.0.0.1:8010`,
origin only) logs in, installs, runs readiness, starts a session -> **stand-in runtime `fake-runtime.mjs`, NOT Unity**
completes; crash scenario ends Interrupted, never Completed. DB and audit rows confirmed; installed folder holds only
listed files + manifest. Screenshots: `docs/images/e2e/01..18`. Stack stays up: `cd app/backend && docker compose stop`
(or `down -v` to reset). Dev config: `app/desktop/surgiflow.config.e2e.json`, secrets in gitignored `app/backend/.env`.
Fixed during the run (with tests): outbox flushed before `ended`/`crashed` reaches the UI (events were lost with 409);
shell config `runtimeArgs` was dropped; `httpApi` now maps backend JSON to UI types.

Open from the run:
- **Resume model conflict (needs the user's decision):** backend expects resume = new linked session
  (`resumedFromSessionId`); web + shell resume under the same session id, so a resumed run could end `completed`.
- Contract lists routes but not response fields: admin screens (users, audit, system) don't match the backend yet;
  session review shows no event list (backend returns only a count); no description/estimate fields.
- After login the shell lands on `/index.html` "Page not found"; unknown training level shows "undefined".
- Seed script has no separate content_manager user. Docs: README says `secrets/` (real: `.secrets/`).

## Skills to use on this project (installed, from skill-scout 2026-11-18)

Security: `ecc:security-review`, `ecc:security-scan`, agent `ecc:security-reviewer`, `ecc:healthcare-phi-compliance`,
`ecc:hipaa-compliance`, agent `ecc:healthcare-reviewer`. App quality: `ecc:fastapi-review`, `ecc:react-review`,
`ecc:e2e-testing`, `ecc:windows-desktop-e2e`, `ecc:frontend-a11y`, `ecc:production-audit`, `ecc:verification-loop`,
`ecc:docker-patterns`, `ecc:postgres-patterns`, `ecc:database-migrations`; project: `unity-ar-conventions`,
`xr-perf-budget`, `medical-accuracy-guard`. Gap: no Electron-specific security skill installed (external skills must be
vetted before install; GitHub search is off-limits per CLAUDE.md).

## Pending (needs the user)

1. Activate the Unity licence (sign in to Unity Hub), then run `SurgiFlow.Runtime.Tests` EditMode tests.
2. Decide on Unity Personal vs Industry for a medical product (ask Unity/legal).
3. Decide max login session age (refresh tokens currently slide forever, O4).
4. Not yet done: Docker postgres/redis + `alembic upgrade head`; glTFast/AR Foundation/Input System Unity packages;
   wiring a Unity scene; SOFA/SofaUnity spike; haptics SDKs; code-signing certificate; installer (electron-builder).

## KB semantic search

```bash
cd tools/kb && uv run kb search "your question" -k 5
```
`search` re-indexes changed notes first; `uv run kb watch` re-indexes continuously.

## How simulations will work (2026-11-19): see `docs/app/10-simulation-realism-starting-guide.md`

One simulation = one signed package (anatomy .glb, cited tissue parameters, instruments, procedure steps and metrics as
json) + the shared Unity runtime (generic step engine behind `IProcedureModule`, solver behind `IBiomechanicsSolver`).
Procedures are data, the engine is code. Realism is built and checked per layer: anatomy from CT/micro-CT, appearance,
rigid interaction (Unity physics OK), soft tissue (SOFA or XPBD after the doc 02 spike, FEBio as reference), haptics,
procedure (clinician-written), measurement (named metrics with units, never competence scores). Doc 10 has an 8-step
recipe for the first vertical slice and the **procedure spec template the user must fill in**.

## Session 2026-12-03: app core finished (step 1 below done)

Lead re-ran: web tsc clean, vitest **21/21**, build OK; desktop **55/55**; backend **96/96**; Unity harness **86/86**
(scratchpad `harness`, temporary; Editor still blocked by licence).
- Resume = **new linked session** (contract already said so): crash records `end: interrupted` at once; resume creates
  a new session with `resumedFromSessionId`, launches with `resumeFromSessionId`; review page links "Resumed from".
- Contract: response shapes in `app/contracts/api-responses.md`; new `GET /sessions/{id}/events` (review shows events);
  `/healthz` liveness + new `/readyz` readiness (503 while shutting down); graceful shutdown (uvicorn 20 s, worker 60 s,
  compose healthcheck on /readyz). Running Docker stack is NOT rebuilt yet (`docker compose up -d --build`).
- Admin/usage/audit/system screens use real shapes; level "Not specified"; content_manager seed user; `.secrets/` docs.
- Post-login "Page not found" fixed (`/index.html` -> `/`). S4-12 partly fixed: Unity refuses packages outside
  `-sf-package-root`; still open: welcome does not prove token knowledge.
- New docs: `docs/app/11-load-balancing.md` (proposal: L7 least-request, no sticky sessions, CDN for objects, PgBouncer,
  split Celery beat before >1 worker; O2 `--forwarded-allow-ips "*"` still open). Research file
  `docs/research/realism-and-academic-rigour-methods.md` rev 2 (anatomy licences, formats, AR, regulation, validity).
- **Readiness gate for medical-grade simulation on paper: NOT MET (0/8)** -> no asset downloads done (Blender already
  installed). Needs: clinician procedure spec, named reviewer, licensed anatomy, cited tissue params, study design,
  regulatory classification, target hardware, solver.
- Known gaps: events arriving before the resumed page mounts are dropped (same as normal start); old `resume: true` flag
  now ignored; `getSession` makes 3 requests; error code naming mixes `_` and `-`.
- PR not created: user's Create PR request is pending a confirmation (CLAUDE.md forbids push/gh).

## Next 3 steps (saved 2026-11-19, end of session; step 1 done 2026-12-03)

1. **Finish the app core:** user picks the resume model (recommended: new linked session via `resumedFromSessionId`);
   implement it in backend, shell and web; add response schemas to the contract; fix admin/review screens, the
   post-login `/index.html` "Page not found" and "undefined" level; close S4-12.
2. **Real Unity in the loop:** user activates the Unity licence; run the Runtime EditMode tests; wire the scene
   (UIDocument + SessionHost + SimulationComposition), install glTFast (close S4-11), load a Blender .glb package, and
   re-run `tools/e2e/run-e2e.mjs` with the Unity player instead of `fake-runtime.mjs`.
3. **First realistic simulation slice:** user + clinician fill the doc 10 spec template for one short procedure segment;
   get one licensed CT-derived model; run the SOFA vs XPBD spike (doc 02) on it; then build the generic step engine.

Later: installer + auto-update (electron-builder, Electron fuses), mobile/tablet scope, JWT rotation, audit log
immutability. No simulation logic before the user's procedure spec.
