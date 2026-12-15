import uuid
from datetime import timedelta

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import create_access_token, hash_refresh_token, new_refresh_token
from app.db.models import RefreshToken, User, as_utc, utcnow


def issue_tokens(db: Session, settings: Settings, user: User, family_id: uuid.UUID | None = None) -> dict:
    token, token_hash = new_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            family_id=family_id or uuid.uuid4(),
            token_hash=token_hash,
            expires_at=utcnow() + timedelta(seconds=settings.refresh_token_ttl_s),
        )
    )
    return {
        "access_token": create_access_token(settings, user.id, user.org_id),
        "refresh_token": token,
        "expires_in": settings.access_token_ttl_s,
    }


def revoke_family(db: Session, family_id: uuid.UUID) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )


def revoke_user_tokens(db: Session, user_id: uuid.UUID) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )


class RefreshError(Exception):
    def __init__(self, reason: str, row: RefreshToken | None = None):
        super().__init__(reason)
        self.reason, self.row = reason, row


def rotate(db: Session, settings: Settings, token: str) -> tuple[User, dict]:
    """Single-use rotation. Presenting an already-used token = theft signal -> revoke the
    whole family (attacker and victim both have to log in again). Caller commits."""
    row = db.query(RefreshToken).filter_by(token_hash=hash_refresh_token(token)).with_for_update().one_or_none()
    if row is None:
        raise RefreshError("unknown")
    if row.revoked_at is not None:
        revoke_family(db, row.family_id)
        raise RefreshError("reuse", row)
    if as_utc(row.expires_at) <= utcnow():
        raise RefreshError("expired", row)
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise RefreshError("inactive", row)
    row.revoked_at = utcnow()
    return user, issue_tokens(db, settings, user, row.family_id)
