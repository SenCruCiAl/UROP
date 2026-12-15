import uuid

from fastapi import APIRouter, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.dialects import postgresql, sqlite

from app.api.v1.simulations import visible_versions
from app.core.audit import audit
from app.core.deps import CurrentUser, DbDep
from app.db.models import Simulation, SimulationVersion, SessionEvent, TrainingSession, User, as_utc, utcnow
from app.schemas.sessions import EventBatch, EventBatchResult, EventOut, SessionCreate, SessionDetail, SessionEnd, SessionOut
from app.services.session_rules import TransitionError, end_transition, status_after_events

router = APIRouter(prefix="/sessions", tags=["sessions"])


def _sees_org_sessions(user: User) -> bool:
    return bool({"instructor", "org_admin"} & set(user.roles))


def _get(db, user: User, session_id: uuid.UUID, *, own: bool, lock: bool = False) -> TrainingSession:
    """own=True: only the trainee who owns the session may write to it."""
    stmt = select(TrainingSession).where(TrainingSession.id == session_id, TrainingSession.org_id == user.org_id)
    if own or not _sees_org_sessions(user):
        stmt = stmt.where(TrainingSession.user_id == user.id)
    s = db.scalars(stmt.with_for_update() if lock else stmt).one_or_none()
    if s is None:
        raise HTTPException(404, "session not found")
    return s


@router.post("", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
def create_session(body: SessionCreate, request: Request, db: DbDep, user: CurrentUser):
    v = db.scalars(
        select(SimulationVersion).join(Simulation).where(
            SimulationVersion.simulation_id == body.simulation_id,
            SimulationVersion.version == body.version,
            SimulationVersion.status.in_(("ready", "published")),
            *visible_versions(user),
        )
    ).one_or_none()
    if v is None:
        raise HTTPException(404, "simulation version not found")
    if body.resumed_from_session_id:
        prev = _get(db, user, body.resumed_from_session_id, own=True)
        if prev.status != "interrupted":
            raise HTTPException(409, "only an interrupted session can be resumed")
    s = TrainingSession(
        org_id=user.org_id,
        user_id=user.id,
        simulation_id=v.simulation_id,
        simulation_version=v.version,
        version_id=v.id,
        device=body.device,
        resumed_from_id=body.resumed_from_session_id,
    )
    db.add(s)
    db.flush()
    audit(db, "session.create", actor=user, request=request, target_type="session", target_id=s.id,
          simulation=v.simulation_id, version=v.version)
    db.commit()
    return s


@router.get("", response_model=list[SessionOut])
def list_sessions(
    request: Request,
    db: DbDep,
    user: CurrentUser,
    user_id: uuid.UUID | None = Query(None, alias="userId"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    stmt = select(TrainingSession).where(TrainingSession.org_id == user.org_id)
    if not _sees_org_sessions(user):
        stmt = stmt.where(TrainingSession.user_id == user.id)
    else:
        if user_id:
            stmt = stmt.where(TrainingSession.user_id == user_id)
        if user_id != user.id:  # reading other clinicians' training records is audited
            audit(db, "session.list", actor=user, request=request, target_type="user", target_id=user_id)
            db.commit()
    return db.scalars(stmt.order_by(TrainingSession.created_at.desc()).limit(limit).offset(offset)).all()


@router.get("/{session_id}", response_model=SessionDetail)
def get_session(session_id: uuid.UUID, request: Request, db: DbDep, user: CurrentUser):
    s = _get(db, user, session_id, own=False)
    if s.user_id != user.id:
        audit(db, "session.read", actor=user, request=request, target_type="session", target_id=s.id)
        db.commit()
    n = db.scalar(select(func.count()).select_from(SessionEvent).where(SessionEvent.session_id == s.id))
    return SessionDetail(**SessionOut.model_validate(s).model_dump(), event_count=n)


@router.get("/{session_id}/events", response_model=list[EventOut])
def list_events(
    session_id: uuid.UUID,
    request: Request,
    db: DbDep,
    user: CurrentUser,
    limit: int = Query(500, ge=1, le=5000),
    offset: int = Query(0, ge=0),
):
    """Recorded events in seq order, as uploaded. Raw facts only: no scoring."""
    s = _get(db, user, session_id, own=False)
    if s.user_id != user.id:
        audit(db, "session.events_read", actor=user, request=request, target_type="session", target_id=s.id)
        db.commit()
    rows = db.scalars(select(SessionEvent).where(SessionEvent.session_id == s.id)
                      .order_by(SessionEvent.seq).limit(limit).offset(offset))
    return [EventOut(seq=e.seq, t=e.t_ms, name=e.name, data=e.data) for e in rows]


@router.post("/{session_id}/events", response_model=EventBatchResult)
def upload_events(session_id: uuid.UUID, body: EventBatch, db: DbDep, user: CurrentUser):
    s = _get(db, user, session_id, own=True, lock=True)
    try:
        new_status = status_after_events(s.status)
    except TransitionError as e:
        raise HTTPException(409, str(e)) from None

    rows = {e.seq: {"session_id": s.id, "seq": e.seq, "t_ms": e.t, "name": e.name, "data": e.data,
                    "received_at": utcnow()} for e in reversed(body.events)}  # in-batch dup seq: first wins
    accepted = 0
    if rows:
        insert = (postgresql if db.get_bind().dialect.name == "postgresql" else sqlite).insert
        # Idempotent by (session_id, seq): an already-stored seq is never overwritten.
        result = db.execute(insert(SessionEvent).values(list(rows.values())).on_conflict_do_nothing())
        accepted = result.rowcount
    if s.status == "created" and new_status == "in_progress":
        s.started_at = utcnow()
    s.status = new_status
    db.commit()
    return EventBatchResult(accepted=accepted, duplicates=len(body.events) - accepted, status=s.status)


@router.post("/{session_id}/end", response_model=SessionOut)
def end_session(session_id: uuid.UUID, body: SessionEnd, request: Request, db: DbDep, user: CurrentUser):
    s = _get(db, user, session_id, own=True, lock=True)
    try:
        new_status = end_transition(s.status, body.status)
    except TransitionError as e:
        raise HTTPException(409, str(e)) from None
    if new_status is None:
        return s  # idempotent repeat
    now = utcnow()
    if s.ended_at is None:  # interrupted -> aborted keeps the original end time
        s.ended_at = now
        s.duration_ms = int((now - as_utc(s.started_at or s.created_at)).total_seconds() * 1000)
    s.status = new_status
    s.summary = body.summary or s.summary
    audit(db, "session.end", actor=user, request=request, target_type="session", target_id=s.id, status=new_status)
    db.commit()
    return s
