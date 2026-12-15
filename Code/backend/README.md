# SurgiFlow backend

FastAPI service implementing `../contracts/README.md` section 3 (REST API) and section 2 (signed packages).
It manages identity, roles, organisations, the simulation catalogue and versions, signed manifests,
content-addressed object downloads, session records/events, audit log, usage analytics (counts and
durations only, never competence scores) and system health. It never processes simulation frames and
contains no medical/surgical algorithms.

## Layout

```
app/main.py                 FastAPI app (+ /healthz liveness)
app/manifest_rules.py       PURE STDLIB manifest validation, path safety, hash checks (shared with the packager)
app/core/                   config (pydantic-settings, SF_ env prefix), security (argon2, JWT, Ed25519),
                            deps (auth + role dependencies), audit, ratelimit (injectable), http_range
app/db/                     SQLAlchemy 2 typed models, engine/session
app/api/v1/                 auth (+ /me), simulations, packages, sessions, content, admin
app/schemas/                Pydantic v2 models (camelCase JSON)
app/services/               auth (refresh rotation), packages (ingest), session_rules (pure), maintenance
app/worker/                 Celery app + tasks: ingest_package, aggregate_usage (15 min), purge_refresh_tokens (6 h)
../database/migrations/versions/0001_initial.py   hand-written initial migration
scripts/seed_dev.py         dev org + users, passwords from env only
scripts/gen_signing_key.py  Ed25519 manifest signing key pair
```

## API (all under `/api/v1`)

Contract routes: `POST /auth/login|refresh|logout`, `GET /me`, `GET /simulations[?q&region&category&level]`,
`GET /simulations/{id}`, `GET /packages/{id}/{version}/manifest`, `.../manifest.sig`,
`GET /packages/objects/{sha256}` (Range), `POST /sessions`, `GET /sessions`, `GET /sessions/{id}`,
`POST /sessions/{id}/events`, `POST /sessions/{id}/end`, `GET /admin/users`, `PATCH /admin/users/{id}`,
`GET /admin/audit`, `GET /admin/system`.

Additions (not yet in the contract - add them there if kept):
- `POST /content/simulations`, `PATCH /content/simulations/{id}` - catalogue entry (content_manager)
- `PUT /content/simulations/{id}/versions/{version}/package` - raw zip body; worker verifies + signs
- `POST /content/simulations/{id}/versions/{version}/publish` - `ready` -> `published` (then immutable)
- `GET /admin/usage` - daily counts/durations
- `POST /sessions` accepts optional `resumedFromSessionId` (resume = new session linked to the interrupted one)

## Rules implemented

- Access JWT 15 min (HS256). Refresh tokens: opaque, stored as sha256, single-use rotation in a family;
  presenting a used token revokes the whole family (audited). Logout revokes the family. Deactivating a
  user revokes all their tokens; roles/active flag are read from the DB on every request.
- Login rate limit per (ip, email) and per ip, Redis fixed window; `get_rate_limiter` is a dependency
  so tests inject `MemoryRateLimiter`.
- Roles: `org_admin` for `/admin/*`, `content_manager` for `/content/*`. Every query is scoped to the
  caller's organisation. Trainees see their own sessions; instructors/org_admins see their org's.
- Sessions: `created -> in_progress` on first event upload; events idempotent by `(session_id, seq)`
  (INSERT ... ON CONFLICT DO NOTHING); end with completed|aborted|interrupted; interrupted can only become
  aborted (never completed). Session stores simulation id + version + version row id.
- Packages: ingest checks zip entry paths, symlinks, manifest schema, id/version match, unlisted/missing
  files, per-file size+sha256 (reading stops at the declared size), stores objects at
  `<object_store>/<sha256>`, then signs the exact manifest bytes (Ed25519, base64). Published versions are
  immutable (upload returns 409; ORM guard rejects edits). Object downloads require auth and an accessible
  version in the caller's org that references the object; 404 otherwise (no cross-org existence leak).
- Audit: login ok/failed/rate-limited, refresh, reuse detection, logout, admin user changes, simulation
  create/update, package upload/ingest/publish, session create/end - with actor, org, ip, time.

## Run (after installing - nothing here downloads anything by itself)

```
cp .env.example .env                      # fill every CHANGE_ME
python -m scripts.gen_signing_key .secrets/manifest_signing_key.pem .secrets/manifest_signing_key.pub.pem
docker compose up --build                 # postgres, redis, migrate, api (127.0.0.1:8000), worker (+beat)
docker compose exec api python -m scripts.seed_dev
```

The public key (`*.pub.pem`) is what the desktop shell bundles. On Linux the secret file must be readable
by uid 10001 inside the container.

Local without Docker: Python 3.12+, `pip install -e .[dev]`, set `SF_DATABASE_URL`, `SF_REDIS_URL`,
`SF_JWT_SECRET`, `SF_SIGNING_KEY_PATH`, `SF_OBJECT_STORE_DIR`, `SF_STAGING_DIR`, then
`alembic upgrade head`, `uvicorn app.main:app`, `celery -A app.worker.celery_app worker -B`.

## Tests

- `python -m pytest tests/test_manifest_rules.py` - stdlib only (manifest rules, Range parsing, session rules).
- `python -m pytest` - also runs `tests/test_api.py` (TestClient + SQLite, in-memory rate limiter,
  synchronous ingest); it is skipped automatically until FastAPI etc. are installed.

## Known limits

- Simulations belong to one organisation; cross-org licensing of a simulation is not modelled yet.
- No admin "create user" endpoint (not in the contract); users come from the seed script for now.
- Objects from a failed ingest may remain in the object store (content-addressed, harmless; no GC yet).
- Worker runs beat embedded (`-B`): run exactly one worker replica until beat is split out.
