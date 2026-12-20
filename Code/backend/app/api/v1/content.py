"""Content management (content_manager role): catalogue entries, package upload, publish."""
import re
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.core.audit import audit
from app.core.config import get_settings
from app.core.deps import ContentManager, DbDep, SettingsDep
from app.db.models import Simulation, SimulationVersion, utcnow
from app.schemas.catalogue import SimulationCreate, SimulationPatch, VersionOut

router = APIRouter(prefix="/content", tags=["content"])
_SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")

IngestQueue = Callable[[uuid.UUID, Path], None]


def get_ingest_queue() -> IngestQueue:
    """Overridden in tests to run the ingest synchronously without Celery."""
    if not get_settings().redis_url:
        raise HTTPException(503, "uploads are off on this server; publish with scripts.publish_cloud")
    from app.worker.tasks import ingest_package

    return lambda version_id, path: ingest_package.delay(str(version_id), str(path))


def _own_simulation(db, user, simulation_id: str) -> Simulation:
    sim = db.get(Simulation, simulation_id)
    if sim is None or sim.org_id != user.org_id:
        raise HTTPException(404, "simulation not found")
    return sim


@router.post("/simulations", status_code=status.HTTP_201_CREATED)
def create_simulation(body: SimulationCreate, request: Request, db: DbDep, user: ContentManager):
    if db.get(Simulation, body.id) is not None:
        raise HTTPException(409, "simulation id already exists")
    db.add(Simulation(org_id=user.org_id, **body.model_dump()))
    audit(db, "simulation.create", actor=user, request=request, target_type="simulation", target_id=body.id)
    db.commit()
    return {"id": body.id}


@router.patch("/simulations/{simulation_id}")
def patch_simulation(simulation_id: str, body: SimulationPatch, request: Request, db: DbDep, user: ContentManager):
    sim = _own_simulation(db, user, simulation_id)
    changes = body.model_dump(exclude_unset=True)
    for k, v in changes.items():
        setattr(sim, k, v)
    audit(db, "simulation.update", actor=user, request=request, target_type="simulation",
          target_id=sim.id, fields=sorted(changes))
    db.commit()
    return {"id": sim.id}


@router.put("/simulations/{simulation_id}/versions/{version}/package", status_code=status.HTTP_202_ACCEPTED,
            response_model=VersionOut)
async def upload_package(
    simulation_id: str,
    version: str,
    request: Request,
    db: DbDep,
    settings: SettingsDep,
    user: ContentManager,
    queue: Annotated[IngestQueue, Depends(get_ingest_queue)],
):
    """Body = the package zip (Content-Type: application/zip). Verified and signed by the worker.
    shortcut: async route (to stream the body) doing short sync DB/file calls; move them to a
    threadpool if uploads become frequent enough to stall the event loop."""
    if not _SEMVER_RE.match(version):
        raise HTTPException(422, "version must be MAJOR.MINOR.PATCH")
    _own_simulation(db, user, simulation_id)
    v = db.query(SimulationVersion).filter_by(simulation_id=simulation_id, version=version).one_or_none()
    if v is not None and v.status != "failed":
        raise HTTPException(409, f"version is {v.status}; versions are immutable, bump the version")

    settings.staging_dir.mkdir(parents=True, exist_ok=True)
    staged = settings.staging_dir / f"{uuid.uuid4().hex}.zip"
    size = 0
    with staged.open("wb") as f:
        async for chunk in request.stream():
            size += len(chunk)
            if size > settings.max_package_bytes:
                f.close()
                staged.unlink()
                raise HTTPException(413, "package too large")
            f.write(chunk)

    if v is None:
        v = SimulationVersion(simulation_id=simulation_id, version=version, created_by=user.id)
        db.add(v)
    else:  # retry after a failed ingest
        v.status, v.error, v.created_by, v.created_at = "processing", None, user.id, utcnow()
    db.flush()
    audit(db, "package.upload", actor=user, request=request, target_type="simulation_version",
          target_id=v.id, simulation=simulation_id, version=version, bytes=size)
    db.commit()
    queue(v.id, staged)
    db.refresh(v)
    return v


@router.post("/simulations/{simulation_id}/versions/{version}/publish", response_model=VersionOut)
def publish(simulation_id: str, version: str, request: Request, db: DbDep, user: ContentManager):
    _own_simulation(db, user, simulation_id)
    v = db.query(SimulationVersion).filter_by(simulation_id=simulation_id, version=version).with_for_update().one_or_none()
    if v is None:
        raise HTTPException(404, "version not found")
    if v.status != "ready":
        raise HTTPException(409, f"only a ready (ingested and signed) version can be published; it is {v.status}")
    v.status, v.published_by, v.published_at = "published", user.id, utcnow()
    audit(db, "package.publish", actor=user, request=request, target_type="simulation_version", target_id=v.id,
          simulation=simulation_id, version=version, manifest_sha256=v.manifest_sha256)
    db.commit()
    return v
