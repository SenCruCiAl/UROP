import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    event,
    inspect,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

BigId = BigInteger().with_variant(Integer, "sqlite")  # sqlite only autoincrements INTEGER PKs


def utcnow() -> datetime:
    return datetime.now(UTC)


def as_utc(dt: datetime) -> datetime:
    """SQLite returns naive datetimes; treat them as UTC."""
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


class Base(DeclarativeBase):
    type_annotation_map = {datetime: DateTime(timezone=True), dict[str, Any]: JSON, list[str]: JSON}


ROLES = ("trainee", "instructor", "content_manager", "org_admin")


class Organisation(Base):
    __tablename__ = "organisations"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organisations.id"), index=True)
    email: Mapped[str] = mapped_column(String(320), unique=True)  # stored lower-cased
    display_name: Mapped[str] = mapped_column(String(200))
    password_hash: Mapped[str] = mapped_column(String(255))
    roles: Mapped[list[str]] = mapped_column(default=list)
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    last_login_at: Mapped[datetime | None]


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    family_id: Mapped[uuid.UUID] = mapped_column(index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(index=True)
    revoked_at: Mapped[datetime | None]


class Simulation(Base):
    __tablename__ = "simulations"
    id: Mapped[str] = mapped_column(String(100), primary_key=True)  # = manifest id
    org_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organisations.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    anatomical_region: Mapped[str | None] = mapped_column(String(100), index=True)
    procedure_category: Mapped[str | None] = mapped_column(String(100), index=True)
    level: Mapped[str | None] = mapped_column(String(50), index=True)
    hardware: Mapped[list[str]] = mapped_column(default=list)
    interaction_modes: Mapped[list[str]] = mapped_column(default=list)
    limitations: Mapped[list[str]] = mapped_column(default=list)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


VERSION_STATUSES = ("processing", "ready", "failed", "published")


class SimulationVersion(Base):
    __tablename__ = "simulation_versions"
    __table_args__ = (UniqueConstraint("simulation_id", "version"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    simulation_id: Mapped[str] = mapped_column(ForeignKey("simulations.id"), index=True)
    version: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(20), default="processing")
    manifest: Mapped[str | None] = mapped_column(Text)  # exact signed bytes (UTF-8)
    manifest_sig: Mapped[str | None] = mapped_column(Text)  # base64 Ed25519
    manifest_sha256: Mapped[str | None] = mapped_column(String(64))
    min_runtime: Mapped[str | None] = mapped_column(String(32))
    validation_status: Mapped[str | None] = mapped_column(String(32))
    procedure: Mapped[dict[str, Any] | None]  # summary of procedure.json (services.packages.procedure_summary)
    error: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    published_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    published_at: Mapped[datetime | None]


_IMMUTABLE_AFTER_PUBLISH = ("simulation_id", "version", "status", "manifest", "manifest_sig", "manifest_sha256",
                            "procedure")


@event.listens_for(SimulationVersion, "before_update")
def _published_is_immutable(_mapper, _conn, target: SimulationVersion) -> None:
    state = inspect(target)
    before = state.attrs.status.history.deleted
    was_published = (before[0] if before else target.status) == "published"
    if was_published and any(state.attrs[a].history.has_changes() for a in _IMMUTABLE_AFTER_PUBLISH):
        raise ValueError("published simulation versions are immutable")


class PackageObject(Base):
    __tablename__ = "package_objects"
    version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("simulation_versions.id", ondelete="CASCADE"), primary_key=True
    )
    path: Mapped[str] = mapped_column(String(500), primary_key=True)
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    size: Mapped[int] = mapped_column(BigInteger)
    kind: Mapped[str] = mapped_column(String(20))


class ObjectBlob(Base):
    """Package file contents, for a host without a permanent disk. Written by scripts.publish_cloud; the API copies
    a file to its object store on first use."""
    __tablename__ = "object_blobs"
    sha256: Mapped[str] = mapped_column(String(64), primary_key=True)
    data: Mapped[bytes] = mapped_column(LargeBinary)


SESSION_STATUSES = ("created", "in_progress", "completed", "interrupted", "aborted")


class TrainingSession(Base):
    __tablename__ = "training_sessions"
    __table_args__ = (
        CheckConstraint(f"status IN ({','.join(repr(s) for s in SESSION_STATUSES)})", name="ck_session_status"),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organisations.id"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    simulation_id: Mapped[str] = mapped_column(ForeignKey("simulations.id"))
    simulation_version: Mapped[str] = mapped_column(String(32))
    version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("simulation_versions.id"))
    device: Mapped[dict[str, Any]] = mapped_column(default=dict)
    status: Mapped[str] = mapped_column(String(20), default="created", index=True)
    resumed_from_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("training_sessions.id"))
    created_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)
    started_at: Mapped[datetime | None]
    ended_at: Mapped[datetime | None]
    duration_ms: Mapped[int | None] = mapped_column(BigInteger)
    summary: Mapped[dict[str, Any] | None]


class SessionEvent(Base):
    __tablename__ = "session_events"
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("training_sessions.id", ondelete="CASCADE"), primary_key=True
    )
    seq: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    t_ms: Mapped[int] = mapped_column(BigInteger)
    name: Mapped[str] = mapped_column(String(100))
    data: Mapped[dict[str, Any]] = mapped_column(default=dict)
    received_at: Mapped[datetime] = mapped_column(default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    at: Mapped[datetime] = mapped_column(default=utcnow, index=True)
    org_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    actor_id: Mapped[uuid.UUID | None]
    action: Mapped[str] = mapped_column(String(64), index=True)
    target_type: Mapped[str | None] = mapped_column(String(64))
    target_id: Mapped[str | None] = mapped_column(String(200))
    ip: Mapped[str | None] = mapped_column(String(64))
    details: Mapped[dict[str, Any]] = mapped_column(default=dict)


class UsageDaily(Base):
    """Usage analytics: counts and durations only - never competence scores."""

    __tablename__ = "usage_daily"
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    org_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    simulation_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    simulation_version: Mapped[str] = mapped_column(String(32), primary_key=True)
    sessions_total: Mapped[int] = mapped_column(default=0)
    sessions_completed: Mapped[int] = mapped_column(default=0)
    sessions_aborted: Mapped[int] = mapped_column(default=0)
    sessions_interrupted: Mapped[int] = mapped_column(default=0)
    total_duration_ms: Mapped[int] = mapped_column(BigInteger, default=0)
