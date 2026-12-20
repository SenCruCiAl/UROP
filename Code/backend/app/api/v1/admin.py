import uuid
from datetime import date

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import select, text

from app.core.audit import audit
from app.core.config import get_settings
from app.core.deps import AdminUser, DbDep
from app.core.ratelimit import get_redis
from app.db.models import AuditLog, UsageDaily, User
from app.schemas.admin import AuditOut, UsageOut, UserOut, UserPatch
from app.services import maintenance
from app.services.auth import revoke_user_tokens

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/users", response_model=list[UserOut])
def list_users(db: DbDep, admin: AdminUser, limit: int = Query(200, ge=1, le=1000), offset: int = Query(0, ge=0)):
    stmt = select(User).where(User.org_id == admin.org_id).order_by(User.email).limit(limit).offset(offset)
    return db.scalars(stmt).all()


@router.patch("/users/{user_id}", response_model=UserOut)
def patch_user(user_id: uuid.UUID, body: UserPatch, request: Request, db: DbDep, admin: AdminUser):
    user = db.get(User, user_id)
    if user is None or user.org_id != admin.org_id:
        raise HTTPException(404, "user not found")
    changes = body.model_dump(exclude_unset=True)
    if user.id == admin.id and (changes.get("is_active") is False or
                                ("roles" in changes and "org_admin" not in changes["roles"])):
        raise HTTPException(409, "you cannot remove your own admin access")
    before = {k: getattr(user, k) for k in changes}
    for k, v in changes.items():
        setattr(user, k, sorted(set(v)) if k == "roles" else v)
    if changes.get("is_active") is False:
        revoke_user_tokens(db, user.id)
    audit(db, "admin.user_update", actor=admin, request=request, target_type="user", target_id=user.id,
          before=before, after={k: getattr(user, k) for k in changes})
    db.commit()
    return user


@router.get("/audit", response_model=list[AuditOut])
def audit_log(
    db: DbDep,
    admin: AdminUser,
    action: str | None = None,
    actor_id: uuid.UUID | None = Query(None, alias="actorId"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    stmt = select(AuditLog).where(AuditLog.org_id == admin.org_id)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if actor_id:
        stmt = stmt.where(AuditLog.actor_id == actor_id)
    return db.scalars(stmt.order_by(AuditLog.id.desc()).limit(limit).offset(offset)).all()


@router.get("/usage", response_model=list[UsageOut])
def usage(db: DbDep, admin: AdminUser, since: date | None = None):
    """Aggregated by the worker every 15 min, or here when there is no worker. Counts and durations only."""
    if not get_settings().redis_url:
        maintenance.aggregate_usage(db, days=90)
    stmt = select(UsageDaily).where(UsageDaily.org_id == admin.org_id)
    if since:
        stmt = stmt.where(UsageDaily.day >= since)
    return db.scalars(stmt.order_by(UsageDaily.day.desc())).all()


def _check(fn) -> dict:
    try:
        return {"ok": True, **(fn() or {})}
    except Exception as e:  # health endpoint reports, never raises
        return {"ok": False, "error": type(e).__name__}


@router.get("/system")
def system(db: DbDep, admin: AdminUser):
    def workers():
        from app.worker.celery_app import celery_app

        replies = celery_app.control.inspect(timeout=1.0).ping() or {}
        if not replies:
            raise RuntimeError("no workers")
        return {"workers": sorted(replies)}

    checks = {"database": _check(lambda: db.execute(text("SELECT 1")) and None)}
    if not get_settings().redis_url:
        return checks
    return {
        **checks,
        "redis": _check(lambda: get_redis().ping() and None),
        "workers": _check(workers),
    }
