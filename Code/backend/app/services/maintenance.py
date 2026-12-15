from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import case, delete, func, select
from sqlalchemy.orm import Session

from app.db.models import RefreshToken, TrainingSession, UsageDaily, utcnow


def aggregate_usage(db: Session, days: int = 2) -> int:
    """Recompute usage_daily for the last `days` days (idempotent: replace those rows).
    Counts and durations only - never scores. Commits; returns rows written."""
    first = utcnow().date() - timedelta(days=days - 1)
    since = datetime.combine(first, time.min, tzinfo=UTC)
    day = func.date(TrainingSession.created_at)

    def count(status: str):
        return func.sum(case((TrainingSession.status == status, 1), else_=0))

    rows = db.execute(
        select(
            day.label("day"),
            TrainingSession.org_id,
            TrainingSession.simulation_id,
            TrainingSession.simulation_version,
            func.count().label("total"),
            count("completed"),
            count("aborted"),
            count("interrupted"),
            func.coalesce(func.sum(TrainingSession.duration_ms), 0),
        )
        .where(TrainingSession.created_at >= since)
        .group_by(day, TrainingSession.org_id, TrainingSession.simulation_id, TrainingSession.simulation_version)
    ).all()
    db.execute(delete(UsageDaily).where(UsageDaily.day >= first))
    for d, org, sim, ver, total, done, aborted, interrupted, dur in rows:
        db.add(
            UsageDaily(
                day=d if isinstance(d, date) else date.fromisoformat(d),  # sqlite returns a string
                org_id=org,
                simulation_id=sim,
                simulation_version=ver,
                sessions_total=total,
                sessions_completed=done,
                sessions_aborted=aborted,
                sessions_interrupted=interrupted,
                total_duration_ms=dur,
            )
        )
    db.commit()
    return len(rows)


def purge_expired_refresh_tokens(db: Session) -> int:
    n = db.execute(delete(RefreshToken).where(RefreshToken.expires_at < utcnow())).rowcount
    db.commit()
    return n
