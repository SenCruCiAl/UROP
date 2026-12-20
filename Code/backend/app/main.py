import asyncio
from contextlib import asynccontextmanager

import redis
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.v1 import router as v1
from app.core.config import get_settings
from app.core.deps import DbDep

_CHECK_TIMEOUT_S = 1.0


def _db_ping(db) -> None:
    db.execute(text("SELECT 1"))


def _redis_ping() -> None:
    redis.Redis.from_url(get_settings().redis_url, socket_timeout=_CHECK_TIMEOUT_S,
                         socket_connect_timeout=_CHECK_TIMEOUT_S).ping()


async def _check(fn, *args) -> str:
    # shortcut: a timed-out check keeps running in its worker thread until the driver gives up; fine at probe rates.
    try:
        await asyncio.wait_for(asyncio.to_thread(fn, *args), _CHECK_TIMEOUT_S)
        return "ok"
    except Exception:  # probe reports, never raises; no error details in an unauthenticated body
        return "fail"

_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
}


class BodyLimit:
    """Caps every request body except the streamed package upload (which has its own limit).
    Counts the bytes actually received, so chunked bodies without Content-Length are covered too."""

    def __init__(self, app, limit: int):
        self.app, self.limit = app, limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or (scope["method"] == "PUT" and scope["path"].endswith("/package")):
            return await self.app(scope, receive, send)
        seen = 0

        async def limited():
            nonlocal seen
            msg = await receive()
            seen += len(msg.get("body", b""))
            if seen > self.limit:
                raise HTTPException(413, "request body too large")
            return msg

        await self.app(scope, limited, send)


def create_app() -> FastAPI:
    settings = get_settings()
    dev = settings.environment == "dev"

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        app.state.shutting_down = True  # /readyz -> 503 so a load balancer drains this instance

    app = FastAPI(
        lifespan=lifespan,
        title="SurgiFlow API",
        version="0.1.0",
        docs_url="/docs" if dev else None,
        redoc_url=None,
        openapi_url="/openapi.json" if dev else None,
    )
    app.state.shutting_down = False
    app.add_middleware(BodyLimit, limit=settings.max_json_body_bytes)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/docs"):  # Swagger UI (dev only) needs its CDN scripts
            return response
        for k, v in _HEADERS.items():
            response.headers.setdefault(k, v)
        response.headers.setdefault("Cache-Control", "no-store")  # session/identity data; objects set their own
        if not dev:
            response.headers.setdefault("Strict-Transport-Security", "max-age=63072000; includeSubDomains")
        return response

    if settings.cors_origins:  # outermost, so preflights and errors carry CORS headers
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_methods=["GET", "POST", "PATCH", "PUT"],
            allow_headers=["Authorization", "Content-Type", "Range"],
            expose_headers=["Content-Range", "Accept-Ranges", "ETag"],
        )
    app.include_router(v1)

    @app.get("/healthz", include_in_schema=False)
    def healthz():  # liveness only; detailed health is /api/v1/admin/system
        return {"ok": True}

    @app.get("/readyz", include_in_schema=False)
    async def readyz(db: DbDep):
        if app.state.shutting_down:
            return JSONResponse({"status": "not_ready", "reason": "shutting_down"}, 503)
        checks = {"db": await _check(_db_ping, db)}
        if get_settings().redis_url:
            checks["redis"] = await _check(_redis_ping)
        if all(v == "ok" for v in checks.values()):
            return {"status": "ready"}
        return JSONResponse({"status": "not_ready", "checks": checks}, 503)

    return app


app = create_app()
