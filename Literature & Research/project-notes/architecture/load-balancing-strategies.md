# Load balancing strategies

*2026-12-03, status: proposed*

Full table of strategies with sources: `Literature & Research/architecture/11-load-balancing.md`. Proposal for [backend-api](backend-api.md): L7 proxy,
least-request (or power of two choices), no sticky sessions (stateless JWT), active health checks on `/readyz`
(added 2026-12-03, 503 while shutting down) + passive ejection; package objects behind a cache/CDN (immutable by sha256,
consistent hashing across cache nodes); Celery stays queue-leveled, split beat before more than one worker; PgBouncer
before read replicas; single Redis. Open: O2 `--forwarded-allow-ips "*"` in security review 2026 11 18.
