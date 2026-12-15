# 11 — Load-balancing strategies (research + proposal)

Status: **research note and proposal only**. No architecture, code, or config changes are made by this doc.
Context: [01-architecture-decisions.md](01-architecture-decisions.md), [Code/contracts/README.md §3](../../Code/contracts/README.md),
[09-security-review.md](09-security-review.md) (finding O2).

Legend: **verified** = read on the linked page during this research (2026-12-03); **search-only** = confirmed via search
result snippets, page not read in full; **unverified** = from general knowledge, no source checked.

## 1. Static strategies (no live load signal)

| Strategy | How it works | Fits | Weaknesses | Source |
|---|---|---|---|---|
| Round robin | Next backend in turn. Default in NGINX and AWS ALB. | Uniform, short requests; identical backends | Ignores slow or long requests; a slow node keeps getting its share | [NGINX](https://nginx.org/en/docs/http/load_balancing.html), [AWS ALB](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-target-groups.html) (verified) |
| Weighted round robin | Round robin where weight = share (NGINX `weight=3` gets 3 of 5). | Mixed instance sizes | Weights are static; wrong under uneven request cost | [NGINX](https://nginx.org/en/docs/http/load_balancing.html), [Envoy](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/load_balancing/load_balancers) (verified) |
| Random / weighted random | Pick uniformly (or by weight) at random. Envoy notes it beats RR when no health checks are configured. ALB offers `weighted_random` (+ anomaly mitigation). | Many LB instances with no shared state | High variance with few backends | [Envoy](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/load_balancing/load_balancers), [AWS ALB](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-target-groups.html) (verified) |
| IP / source hash | Hash client IP → backend; NGINX `ip_hash` is its stickiness mechanism. | Legacy stateful apps without cookies | NAT/corporate proxies collapse many users onto one IP → hot spots; remaps when a node leaves | [NGINX](https://nginx.org/en/docs/http/load_balancing.html) (verified) |
| Consistent hashing (ring hash) | Hosts placed on a hash ring; key goes to next host clockwise. Removing 1 of N hosts moves ~1/N of keys. | Cache locality (same key → same cache node) | Load can be uneven without many virtual nodes; hot keys still hot | [Karger et al., STOC 1997](https://cs.brown.edu/courses/csci2950-u/f09/papers/chash97stoc.pdf) (search-only), [Envoy](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/load_balancing/load_balancers) (verified) |
| Maglev hashing | Consistent hashing via a fixed lookup table (65,537 entries in Envoy); faster build/lookup than ring. | Very high packet/request rates; L4 LBs | More keys move on host change than ring hash | [Maglev, NSDI 2016](https://research.google/pubs/maglev-a-fast-and-reliable-software-network-load-balancer/) (search-only), [Envoy](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/load_balancing/load_balancers) (verified) |
| URL / path hash | Hash request URI (HAProxy `balance uri`, NGINX `hash $request_uri consistent`) → backend. | Caches / object stores keyed by URL | Popular URLs overload one node | [HAProxy manual §4.2 `balance`](https://docs.haproxy.org/2.8/configuration.html#4.2-balance) (search-only; section not read); NGINX `hash` directive unverified |

## 2. Dynamic strategies (use a live load signal)

| Strategy | How it works | Fits | Weaknesses | Source |
|---|---|---|---|---|
| Least connections | New request → backend with fewest active connections (NGINX `least_conn`, HAProxy `leastconn`). | Requests of uneven duration (downloads, long polls) | Connection count ≠ cost; each LB instance sees only its own connections | [NGINX](https://nginx.org/en/docs/http/load_balancing.html) (verified) |
| Weighted least connections | Least connections scaled by weight. | Mixed instance sizes + uneven requests | Same as above | [NGINX](https://nginx.org/en/docs/http/load_balancing.html) (weights "also work with least-connected", verified) |
| Least outstanding requests | Count in-flight HTTP requests, not TCP connections (matters with HTTP/2 multiplexing / keep-alive). AWS ALB `least_outstanding_requests`. | L7 APIs behind keep-alive | Same visibility limit per LB node | [AWS ALB](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-target-groups.html) (verified) |
| Least response time | NGINX `least_time header\|last_byte [inflight]`: lowest average response time + fewest active connections. | Heterogeneous backends | NGINX Plus only (unverified); latency signal lags, can herd | [NGINX](https://nginx.org/en/docs/http/load_balancing.html) (verified) |
| EWMA latency-aware | Score = exponentially weighted moving average of latency × in-flight; pick lowest (Finagle/Linkerd "peak EWMA"). | Client-side / mesh LB across many replicas | Tuning decay; cold-start bias | unverified |
| Power of two random choices (P2C) | Sample 2 backends at random, send to the less loaded. d=2 gives an exponential improvement over d=1; d=3 only a constant factor more. Envoy "least request" uses P2C when weights are equal; HAProxy `balance random` defaults to 2 draws. | Many independent LB instances with stale/partial load info; avoids herding onto one "least loaded" node | Needs a load signal per backend | [Mitzenmacher, TPDS 2001](https://www.eecs.harvard.edu/~michaelm/postscripts/tpds2001.pdf) (search-only, abstract), [Envoy](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/load_balancing/load_balancers) (verified), [HAProxy blog](https://www.haproxy.com/blog/power-of-two-load-balancing) (search-only) |
| Resource / agent-based | Backend agent reports capacity (CPU, concurrency) to the LB. AWS ALB "Target Optimizer" enforces max concurrent requests per target via an installed agent; HAProxy `agent-check` (unverified). | Heavy, variable-cost requests | Extra moving part; agent failure must fail health | [AWS ALB](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-target-groups.html) (verified) |

## 3. Layers and placement

| Option | How it works | Fits | Weaknesses | Source |
|---|---|---|---|---|
| L4 (TCP/UDP, passthrough) | Forwards packets/connections unchanged; no HTTP awareness. | Raw throughput, non-HTTP, end-to-end TLS | No path routing, no per-request balancing, no HTTP health semantics | [Google Cloud LB overview](https://docs.cloud.google.com/load-balancing/docs/load-balancing-overview) (verified) |
| L7 (HTTP proxy) | Terminates the connection; routes per request on host/path/headers. | HTTP APIs, path routing, TLS termination, per-request LB | Proxy CPU cost; must forward client IP correctly | [Google Cloud LB overview](https://docs.cloud.google.com/load-balancing/docs/load-balancing-overview) (verified) |
| DNS / GeoDNS | Resolver returns different IPs per region / health. | Multi-region failover | Client DNS caching delays failover (AWS notes 60 s TTL); coarse | [AWS ALB (Route 53 failover)](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-target-groups.html) (verified); geolocation routing unverified |
| Anycast | One IP announced from many sites; routing picks the nearest. Google global LBs use a single anycast IP with multi-region failover. | Global entry point | Needs provider/BGP; not self-hostable at small scale | [Google Cloud LB overview](https://docs.cloud.google.com/load-balancing/docs/load-balancing-overview) (verified) |
| Proxy (central LB) | NGINX/HAProxy/Envoy/ALB in front of replicas. | Default for web apps | Extra hop; LB itself must be HA | NGINX/Envoy pages above |
| Client-side | Client holds the replica list and picks (gRPC, Finagle). | Internal service-to-service | Every client must implement LB + discovery | unverified |
| Service mesh | Sidecar proxy (Envoy) per pod does client-side LB, retries, mTLS. | Many microservices | Heavy operational cost for a small system | unverified |

## 4. Supporting mechanisms

| Mechanism | Summary | Source |
|---|---|---|
| Active health checks | LB polls each target; ALB routes only to healthy targets; new targets get traffic after the first passing check. | [AWS ALB](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-target-groups.html) (verified) |
| Passive health checks | Watch real traffic: NGINX OSS marks a server failed after `max_fails` (default 1) within `fail_timeout`, then probes it with live requests. | [NGINX](https://nginx.org/en/docs/http/load_balancing.html) (verified) |
| Liveness vs readiness | Liveness failure → restart; readiness failure → removed from Service endpoints (no traffic) without restart. Overly aggressive liveness probes can cascade under load. | [Kubernetes probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) (verified) |
| Session persistence (sticky) | ALB `lb_cookie`/`app_cookie` (off by default), NGINX `ip_hash`. Needed only when a server holds per-user state. A **stateless JWT** API keeps no server-side session, so any replica can serve any request and stickiness only hurts balance. | [AWS ALB](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-target-groups.html), [NGINX](https://nginx.org/en/docs/http/load_balancing.html) (verified); JWT reasoning is ours |
| Connection draining | Deregistered target gets no new requests but finishes in-flight ones; ALB `deregistration_delay` default 300 s. Pair with app graceful shutdown. | [AWS ALB](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-target-groups.html) (verified) |
| Slow start | New target gets a linearly rising share (ALB 30–900 s, off by default). | [AWS ALB](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-target-groups.html) (verified) |
| TLS termination | L7 proxy terminates TLS; passthrough LBs leave it to backends. | [Google Cloud LB overview](https://docs.cloud.google.com/load-balancing/docs/load-balancing-overview) (verified) |
| Forwarded headers | Uvicorn trusts `X-Forwarded-For/Proto` only from `--forwarded-allow-ips` (default `127.0.0.1,::1`; `*` trusts everyone → spoofable client IP). | [uvicorn settings](https://github.com/encode/uvicorn/blob/master/docs/settings.md) (verified) |
| Rate limiting | Per-client limits at the edge (NGINX `limit_req`, Envoy rate-limit filter). | unverified |
| Autoscaling interaction | LB must pick up new targets (health check + slow start) and drain removed ones. Autoscaling consumers without bounding their downstream rate just moves overload to the DB. | [AWS ALB](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-target-groups.html), [Azure queue-based load leveling](https://learn.microsoft.com/en-us/azure/architecture/patterns/queue-based-load-leveling) (verified) |
| Queue-based load leveling | Queue buffers bursts; workers pull at their own pace. Consumers must be idempotent (at-least-once), use dead-letter handling, watch queue depth. Not for low-latency synchronous calls. | [Azure pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/queue-based-load-leveling) (verified) |
| Celery prefetch | Long tasks: `worker_prefetch_multiplier=1` + `task_acks_late=True` so a worker reserves one task at a time; tasks must be idempotent. | [Celery optimizing guide](https://docs.celeryq.dev/en/stable/userguide/optimizing.html) (verified) |
| DB connection pooling | PgBouncer session / transaction / statement modes. Transaction mode breaks session features (SET, LISTEN, session advisory locks, PREPARE unless `max_prepared_statements` > 0). | [PgBouncer features](https://www.pgbouncer.org/features.html) (verified) |

## 5. Recommendation for SurgiFlow — PROPOSAL, not adopted

Current state (read from repo, 2026-12-03): one `api` container (uvicorn, `--proxy-headers --forwarded-allow-ips "*"`,
`Code/backend/Dockerfile`), `/healthz` = liveness only (`app/main.py`), detailed health at `GET /api/v1/admin/system`;
Celery already uses `worker_prefetch_multiplier=1` + `task_acks_late=True` (`app/worker/celery_app.py`); the worker
runs with embedded beat (`-B`) and compose warns to run exactly one replica (`docker-compose.yml`).

| Tier | Proposed strategy | Why |
|---|---|---|
| Edge | One L7 reverse proxy (NGINX, HAProxy, Caddy or a cloud ALB) terminating TLS, in front of N `api` replicas. Basic per-IP rate limit on `/auth/*`. | HTTP API; TLS in one place; path routing for `/packages/objects/*` |
| API (FastAPI) | **Least outstanding requests / least connections** (P2C variant if the proxy offers it, e.g. Envoy least request, HAProxy `random`). **No sticky sessions.** Active health check on a readiness endpoint; passive ejection as backup. | Stateless JWT → any replica serves any request; request durations vary (sync vs. ingest uploads), so load-aware beats round robin |
| Package objects `GET /packages/objects/{sha256}` | Put a cache/CDN in front (objects are immutable and content-addressed, so long `Cache-Control: immutable` is safe). If several cache nodes: **consistent hashing on the sha256 path** for cache locality. Keep Range + `ETag` (already exposed via CORS headers) so resumes work through the cache. Least connections behind the cache for origin fetches. | Same hash always hits the same cache node; ring hash moves only ~1/N keys when a node changes |
| Celery workers | **Queue-based load leveling** via Redis broker (already the design). Keep prefetch=1 + acks_late for long ingest tasks; scale by worker count based on queue depth. **Before scaling beyond 1 worker, split beat into its own single service** (per the compose comment). Separate queue for long ingest vs short tasks (proposal; unverified need). | Workers pull, so no LB algorithm is needed; prefetch=1 stops one worker hoarding long tasks |
| PostgreSQL | Now: single primary. Next: **PgBouncer** in front (transaction mode only if the app avoids session features — check SQLAlchemy prepared statements / advisory locks first). Later: read replicas for read-heavy endpoints (catalog, analytics) with a primary-only path for writes and read-your-writes flows. | Connection count, not query routing, is the first limit when API replicas multiply |
| Redis | Single instance (it is both broker and cache). Later: Sentinel / managed Redis for failover; do not shard the broker. No client-side LB. | Small dataset; sharding a Celery broker adds risk without benefit (unverified at this scale) |

### What the backend must provide before any of this

1. **Readiness endpoint** (e.g. `/readyz`) that checks DB + Redis reachability and returns 503 while starting or draining.
   `/healthz` stays a cheap liveness check (do not hit the DB from liveness — cascading-restart risk per Kubernetes docs).
2. **Graceful shutdown**: on SIGTERM, fail readiness, stop accepting, finish in-flight requests within the proxy's drain
   window (uvicorn `--timeout-graceful-shutdown`; value to be chosen); Celery warm shutdown for workers.
3. **Forwarded headers (open finding O2)**: replace `--forwarded-allow-ips "*"` with the real proxy IP/CIDR at deployment.
   With `*`, any client can forge `X-Forwarded-For`, which corrupts audit IPs (`app/core/audit.py`) and any per-IP rate limit.
4. **Immutable cache headers** on package objects (`Cache-Control: public, max-age=…, immutable` + strong `ETag`) —
   only if objects are not access-controlled per user; if they are, the CDN needs signed URLs instead (open question).
5. **No in-process state** that must survive across requests (already true for JWT auth; keep it so).

### Open questions for the user

- Deployment target (single VM with compose, Kubernetes, or a cloud LB)? This picks the concrete proxy.
- Are package objects public-by-hash or per-user authorized? Decides CDN caching vs signed URLs.
- Expected concurrent users/sessions — at small scale, one proxy + 2 API replicas is enough; most of this table is "later".
