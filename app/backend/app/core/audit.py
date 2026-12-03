import uuid
from typing import Any

from fastapi import Request
from sqlalchemy.orm import Session

from app.db.models import AuditLog, User


def client_ip(request: Request | None) -> str | None:
    # Behind a proxy run uvicorn with --proxy-headers --forwarded-allow-ips so this is the real client.
    return request.client.host if request and request.client else None


def audit(
    db: Session,
    action: str,
    *,
    actor: User | None = None,
    org_id: uuid.UUID | None = None,
    request: Request | None = None,
    target_type: str | None = None,
    target_id: Any = None,
    **details: Any,
) -> None:
    """Add an audit row to the current transaction (who, what, when, ip). Caller commits,
    so the audit entry and the change it records land atomically."""
    db.add(
        AuditLog(
            org_id=org_id or (actor.org_id if actor else None),
            actor_id=actor.id if actor else None,
            action=action,
            target_type=target_type,
            target_id=str(target_id) if target_id is not None else None,
            ip=client_ip(request),
            details=details,
        )
    )
