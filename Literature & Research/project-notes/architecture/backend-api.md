# Backend REST API (`/api/v1`)

*2026-11-18, status: active*

FastAPI + PostgreSQL + Redis + Celery.

- Auth: `POST /auth/login|refresh|logout` - JWT access (15 min) + rotating refresh token. `GET /me`.
- Catalogue: `GET /simulations` (q, region, category, level), `GET /simulations/{id}`.
- Packages: `GET /packages/{id}/{version}/manifest` (+ `.sig`), `GET /packages/objects/{sha256}` (Range).
- Sessions: `POST /sessions` (optional `resumedFromSessionId`), `GET /sessions[/{id}]`,
  `POST /sessions/{id}/events` (idempotent by seq), `POST /sessions/{id}/end`.
- Admin: `/admin/users`, `/admin/audit`, `/admin/system`, `/admin/usage` (no scores). `/content/*` for content_manager.
- Roles: `trainee`, `instructor`, `content_manager`, `org_admin`; enforced server side.
- Session status: `created | in_progress | completed | interrupted | aborted`.

Not in the contract: `/app/latest` (see BUG 002 updater missing app latest).
See BUG 001 login token handoff, [system-overview](system-overview.md).
