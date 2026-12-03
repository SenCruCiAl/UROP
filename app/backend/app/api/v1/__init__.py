from fastapi import APIRouter

from app.api.v1 import admin, auth, content, packages, releases, sessions, simulations

router = APIRouter(prefix="/api/v1")
for r in (auth, simulations, packages, sessions, content, admin, releases):
    router.include_router(r.router)
