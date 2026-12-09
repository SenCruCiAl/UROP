from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.core.audit import audit, client_ip
from app.core.deps import CurrentUser, DbDep, SettingsDep
from app.core.ratelimit import RateLimiter, get_rate_limiter
from app.core.security import hash_refresh_token, verify_password
from app.db.models import Organisation, RefreshToken, User, utcnow
from app.schemas.auth import LoginIn, MeOut, OrganisationOut, RefreshIn, TokenOut
from app.services.auth import RefreshError, issue_tokens, revoke_family, rotate

router = APIRouter(tags=["auth"])
_BAD_LOGIN = HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid email or password")


@router.post("/auth/login", response_model=TokenOut)
def login(
    body: LoginIn,
    request: Request,
    db: DbDep,
    settings: SettingsDep,
    limiter: Annotated[RateLimiter, Depends(get_rate_limiter)],
):
    email = body.email.strip().lower()
    ip = client_ip(request) or "unknown"
    keys = (f"login:{ip}:{email}", f"login-ip:{ip}", f"login-acct:{email}")
    limits = (settings.login_max_attempts, settings.login_max_attempts * 10,
              settings.login_max_attempts_per_account or settings.login_max_attempts * 3)
    if not all([limiter.hit(k, n, settings.login_window_s) for k, n in zip(keys, limits)]):
        audit(db, "auth.login_rate_limited", request=request, email=email)
        db.commit()
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "too many login attempts, try again later")

    user = db.query(User).filter_by(email=email).one_or_none()
    if not verify_password(user.password_hash if user else None, body.password) or not user.is_active:
        audit(db, "auth.login_failed", org_id=user.org_id if user else None, request=request, email=email)
        db.commit()
        raise _BAD_LOGIN
    limiter.reset(keys[0])
    limiter.reset(keys[2])
    user.last_login_at = utcnow()
    tokens = issue_tokens(db, settings, user)
    audit(db, "auth.login", actor=user, request=request)
    db.commit()
    return tokens


@router.post("/auth/refresh", response_model=TokenOut)
def refresh(body: RefreshIn, request: Request, db: DbDep, settings: SettingsDep):
    try:
        user, tokens = rotate(db, settings, body.refresh_token)
    except RefreshError as e:
        if e.row is not None:
            action = "auth.refresh_reuse_detected" if e.reason == "reuse" else "auth.refresh_rejected"
            owner = db.get(User, e.row.user_id)
            audit(db, action, actor=owner, request=request, reason=e.reason, family=str(e.row.family_id))
            db.commit()  # persists the family revocation on reuse
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid refresh token") from None
    audit(db, "auth.refresh", actor=user, request=request)
    db.commit()
    return tokens


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(body: RefreshIn, request: Request, db: DbDep, user: CurrentUser):
    row = db.query(RefreshToken).filter_by(token_hash=hash_refresh_token(body.refresh_token)).one_or_none()
    if row is not None and row.user_id == user.id:
        revoke_family(db, row.family_id)
    audit(db, "auth.logout", actor=user, request=request)
    db.commit()


@router.get("/me", response_model=MeOut)
def me(user: CurrentUser, db: DbDep):
    org = db.get(Organisation, user.org_id)
    return MeOut(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        roles=user.roles,
        organisation=OrganisationOut(id=org.id, name=org.name),
    )
