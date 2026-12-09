import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import Field

from app.schemas import CamelModel

Role = Literal["trainee", "instructor", "content_manager", "org_admin"]


class UserOut(CamelModel):
    id: uuid.UUID
    email: str
    display_name: str
    roles: list[str]
    is_active: bool
    created_at: datetime
    last_login_at: datetime | None


class UserPatch(CamelModel):
    display_name: str | None = Field(None, min_length=1, max_length=200)
    roles: list[Role] | None = None
    is_active: bool | None = None


class AuditOut(CamelModel):
    id: int
    at: datetime
    actor_id: uuid.UUID | None
    action: str
    target_type: str | None
    target_id: str | None
    ip: str | None
    details: dict[str, Any]


class UsageOut(CamelModel):
    day: date
    simulation_id: str
    simulation_version: str
    sessions_total: int
    sessions_completed: int
    sessions_aborted: int
    sessions_interrupted: int
    total_duration_ms: int
