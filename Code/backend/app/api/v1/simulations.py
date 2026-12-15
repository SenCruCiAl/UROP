from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import or_, select

from app.core.deps import CurrentUser, DbDep
from app.db.models import Simulation, SimulationVersion, User
from app.schemas.catalogue import SimulationDetail, SimulationSummary, VersionOut

router = APIRouter(prefix="/simulations", tags=["catalogue"])


def can_see_unpublished(user: User) -> bool:
    return "content_manager" in user.roles


def visible_versions(user: User):
    """Org-scoped filter on SimulationVersion joined to Simulation."""
    cond = [Simulation.org_id == user.org_id]
    if not can_see_unpublished(user):
        cond.append(SimulationVersion.status == "published")
    return cond


def _semver_key(v: SimulationVersion):
    return tuple(int(x) for x in v.version.split("."))


@router.get("", response_model=list[SimulationSummary])
def list_simulations(
    user: CurrentUser,
    db: DbDep,
    q: str | None = Query(None, max_length=100),
    region: str | None = None,
    category: str | None = None,
    level: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    stmt = select(Simulation).where(Simulation.org_id == user.org_id)
    if not can_see_unpublished(user):
        stmt = stmt.where(
            select(SimulationVersion.id)
            .where(SimulationVersion.simulation_id == Simulation.id, SimulationVersion.status == "published")
            .exists()
        )
    if q:
        like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        stmt = stmt.where(or_(Simulation.title.ilike(like, escape="\\"), Simulation.description.ilike(like, escape="\\")))
    if region:
        stmt = stmt.where(Simulation.anatomical_region == region)
    if category:
        stmt = stmt.where(Simulation.procedure_category == category)
    if level:
        stmt = stmt.where(Simulation.level == level)
    sims = db.scalars(stmt.order_by(Simulation.title).limit(limit).offset(offset)).all()

    published = db.scalars(
        select(SimulationVersion).where(
            SimulationVersion.simulation_id.in_([s.id for s in sims]), SimulationVersion.status == "published"
        )
    ).all()
    latest: dict[str, SimulationVersion] = {}
    for v in published:
        if v.simulation_id not in latest or _semver_key(v) > _semver_key(latest[v.simulation_id]):
            latest[v.simulation_id] = v
    return [
        SimulationSummary.model_validate(s).model_copy(
            update={"latest_version": latest[s.id].version if s.id in latest else None}
        )
        for s in sims
    ]


@router.get("/{simulation_id}", response_model=SimulationDetail)
def get_simulation(simulation_id: str, user: CurrentUser, db: DbDep):
    sim = db.get(Simulation, simulation_id)
    if sim is None or sim.org_id != user.org_id:
        raise HTTPException(404, "simulation not found")
    versions = sorted(
        db.scalars(
            select(SimulationVersion).join(Simulation).where(
                SimulationVersion.simulation_id == sim.id, *visible_versions(user)
            )
        ).all(),
        key=_semver_key,
        reverse=True,
    )
    if not versions and not can_see_unpublished(user):
        raise HTTPException(404, "simulation not found")
    latest = next((v.version for v in versions if v.status == "published"), None)
    return SimulationDetail(
        **SimulationSummary.model_validate(sim).model_dump(exclude={"latest_version"}),
        latest_version=latest,
        description=sim.description,
        hardware=sim.hardware,
        interaction_modes=sim.interaction_modes,
        limitations=sim.limitations,
        versions=[VersionOut.model_validate(v) for v in versions],
    )
