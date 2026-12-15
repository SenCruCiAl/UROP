import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import Field

from app.schemas import CamelModel


class SessionCreate(CamelModel):
    simulation_id: str = Field(max_length=100)
    version: str = Field(max_length=32)
    device: dict[str, Any] = {}
    resumed_from_session_id: uuid.UUID | None = None


class EventIn(CamelModel):
    seq: int = Field(ge=0, le=2**63 - 1)  # BIGINT column
    t: int = Field(ge=0, le=2**63 - 1, description="ms since session start")
    name: str = Field(min_length=1, max_length=100)
    data: dict[str, Any] = {}


class EventOut(CamelModel):
    seq: int
    t: int
    name: str
    data: dict[str, Any]


class EventBatch(CamelModel):
    events: list[EventIn] = Field(max_length=5000)


class EventBatchResult(CamelModel):
    accepted: int
    duplicates: int
    status: str


class SessionEnd(CamelModel):
    status: Literal["completed", "aborted", "interrupted"]
    summary: dict[str, Any] = {}


class SessionOut(CamelModel):
    id: uuid.UUID
    user_id: uuid.UUID
    simulation_id: str
    simulation_version: str
    device: dict[str, Any]
    status: str
    resumed_from_id: uuid.UUID | None
    created_at: datetime
    started_at: datetime | None
    ended_at: datetime | None
    duration_ms: int | None
    summary: dict[str, Any] | None


class SessionDetail(SessionOut):
    event_count: int
