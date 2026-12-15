# SurgiFlow end-to-end run

Drives the **real** Electron shell + built web UI against the **real** Docker backend over the Chrome DevTools
Protocol. Dependency-free (Node 22+ built-in `WebSocket` + `fetch`).

## Real vs stand-in

| Part | In this run |
|---|---|
| Backend (FastAPI, Postgres, Redis, Celery worker) | real, `Code/backend` on Docker |
| Asset | real Blender 5.2 export through `Simulations/pipeline/blender/surgiflow_export.py`, but the content is a **placeholder cube** ("Pipeline test asset (placeholder)", validation `draft`) |
| Package build / verify / sign | real (`build_package.py`, `verify_package.py`, worker Ed25519 signing) |
| Electron shell, web UI, package cache, downloader, outbox | real (`Code/app-core`, `Code/frontend/dist`) |
| Simulation runtime | **STAND-IN**: `Code/app-core/test/fixtures/fake-runtime.mjs` run by `node.exe`. It speaks IPC protocol 1 but is **not Unity** (no Unity licence, no player build). The readiness check shows its version as `0.9.0-fake-runtime`. |

## Prerequisites

Docker Desktop running, Node 22+, uv-created `Code/backend/.venv`, Blender 5.2, `npm install` done in `Code/frontend` and
`Code/app-core`, the dev signing key at `Code/backend/.secrets/manifest_signing_key.pem` (public half:
`Code/app-core/config/package-signing-public.pem`).

`Code/backend/.env` (gitignored, random values; see `.env.example`) must also set `API_HOST_PORT=8010`,
`SIGNING_KEY_FILE=./.secrets/manifest_signing_key.pem`, `SF_APP_RELEASES={"win32-x64/stable": {...}}`,
`SF_SEED_ADMIN_*` (org_admin + content_manager) and `SF_SEED_TRAINEE_*`.

## Set up once (from the repo root, Git Bash)

```bash
(cd Code/backend && docker compose up -d --build && docker compose exec -T api python -m scripts.seed_dev)
"/c/Program Files/Blender Foundation/Blender 5.2/blender.exe" --background --factory-startup \
  --python Code/tools/e2e/make_placeholder_asset.py -- Code/tools/e2e/.work/asset
D=Code/tools/e2e/.work/asset/export/pipeline-test
python Simulations/pipeline/packager/build_package.py $D --id e2e.pipeline-test --version 0.1.0 \
  --title "Pipeline test asset (placeholder)" --min-runtime 0.5.0 --entry pipeline-test.glb \
  --region Placeholder --category "Pipeline test" --validation-status draft
python Simulations/pipeline/packager/verify_package.py $D
Code/backend/.venv/Scripts/python Code/tools/e2e/publish_package.py $D      # upload, ingest, publish, verify signature
(cd Code/frontend && VITE_API_BASE_URL=http://127.0.0.1:8010 npm run build)   # origin only: the web adds /api/v1
```

## Publish real content (root canal: `endo.root-canal-access`)

Once `Simulations/packages/endo.root-canal-access/` holds a built, verified package (`manifest.json` + listed files, including
`procedure.json`), from the repo root with the Docker stack up:

```bash
(cd Code/backend && docker compose up -d --build && docker compose exec -T api python -m scripts.seed_dev)  # once: migration 0002 + catalogue entry
python Simulations/pipeline/packager/verify_package.py Simulations/packages/endo.root-canal-access
Code/backend/.venv/Scripts/python Code/tools/e2e/publish_package.py Simulations/packages/endo.root-canal-access
```

The helper uploads, waits for ingest (the worker validates `procedure.json` against
`Code/contracts/procedure-definition.schema.json`; an invalid one fails the version and the error is printed),
publishes, verifies the signed manifest, and checks that `GET /simulations/endo.root-canal-access` returns a
`procedure` summary. Ids other than `e2e.*` are never created by the helper: their catalogue entry comes from the seed.
Re-running is safe (a published version is only re-checked; a failed one is re-uploaded).

## Run (one command)

```bash
node Code/tools/e2e/run-e2e.mjs
```

Two scenarios, each in a fresh Electron user-data dir under `Code/tools/e2e/.work/` (config copied from
`Code/app-core/surgiflow.config.e2e.json`): **complete** (login, library, package files, install with progress,
readiness, start, stand-in ends `completed`, result page says Completed, installed folder holds only listed files +
manifest) and **crash** (stand-in exits after a checkpoint, recovery panel, resume from checkpoint relaunches it,
it crashes again, end as interrupted, result page says Interrupted). Screenshots: `Project Info/images/e2e/NN-*.png`;
summary with session ids: `Code/tools/e2e/.work/last-run.json`. Exit code 0 only if every assertion passes.
Environment overrides: `E2E_CDP_PORT` (default 9333), `E2E_API_BASE_URL`.

Check the database afterwards:

```bash
cd Code/backend
docker compose exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "select id,status,(select count(*) from session_events e where e.session_id=s.id) events from training_sessions s order by created_at"'
```

## Stop / reset

```bash
cd Code/backend
docker compose stop          # stop, keep data
docker compose down -v       # stop and DELETE the database, Redis and package volumes (full reset)
```

`Code/tools/e2e/.work/` (asset export, user-data dirs, logs) is gitignored; move it to `_to_delete/` to start clean.
