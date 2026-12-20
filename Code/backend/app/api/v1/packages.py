import re

from fastapi import APIRouter, Header, HTTPException, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from app.api.v1.simulations import visible_versions
from app.core.deps import CurrentUser, DbDep, SettingsDep
from app.core.http_range import RangeNotSatisfiable, parse_range
from app.db.models import PackageObject, Simulation, SimulationVersion, User
from app.services.packages import object_path, restore_object

router = APIRouter(prefix="/packages", tags=["packages"])
_SHA_RE = re.compile(r"^[0-9a-f]{64}$")
CHUNK = 256 * 1024


def _version(db, user: User, simulation_id: str, version: str) -> SimulationVersion:
    v = db.scalars(
        select(SimulationVersion)
        .join(Simulation)
        .where(
            SimulationVersion.simulation_id == simulation_id,
            SimulationVersion.version == version,
            SimulationVersion.manifest_sig.is_not(None),  # only ingested (signed) versions
            *visible_versions(user),
        )
    ).one_or_none()
    if v is None:
        raise HTTPException(404, "package not found")
    return v


@router.get("/{simulation_id}/{version}/manifest")
def manifest(simulation_id: str, version: str, user: CurrentUser, db: DbDep):
    v = _version(db, user, simulation_id, version)
    # Exact signed bytes - never re-serialise, or the signature breaks.
    return Response(v.manifest.encode("utf-8"), media_type="application/json", headers={"ETag": f'"{v.manifest_sha256}"'})


@router.get("/{simulation_id}/{version}/manifest.sig")
def manifest_sig(simulation_id: str, version: str, user: CurrentUser, db: DbDep):
    return Response(_version(db, user, simulation_id, version).manifest_sig, media_type="text/plain")


@router.get("/objects/{sha256}")
def get_object(sha256: str, user: CurrentUser, db: DbDep, settings: SettingsDep, range: str | None = Header(None)):
    if not _SHA_RE.match(sha256):
        raise HTTPException(404, "object not found")
    allowed = db.scalars(
        select(PackageObject.size)
        .join(SimulationVersion, SimulationVersion.id == PackageObject.version_id)
        .join(Simulation)
        .where(PackageObject.sha256 == sha256, *visible_versions(user))
        .limit(1)
    ).first()
    path = object_path(settings, sha256)
    # Same 404 for "no access" and "missing" so object existence is not disclosed across orgs.
    if allowed is None or not (path.is_file() or restore_object(db, settings, sha256)):
        raise HTTPException(404, "object not found")

    size = path.stat().st_size
    headers = {
        "Accept-Ranges": "bytes",
        "ETag": f'"{sha256}"',
        "Cache-Control": "private, max-age=31536000, immutable",
    }
    try:
        rng = parse_range(range, size)
    except RangeNotSatisfiable:
        raise HTTPException(416, "range not satisfiable", headers={"Content-Range": f"bytes */{size}"}) from None
    start, end = rng if rng else (0, size - 1)
    length = end - start + 1 if size else 0

    def body():
        with path.open("rb") as f:
            f.seek(start)
            left = length
            while left > 0 and (chunk := f.read(min(CHUNK, left))):
                left -= len(chunk)
                yield chunk

    headers["Content-Length"] = str(length)
    if rng:
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    return StreamingResponse(body(), status_code=206 if rng else 200, media_type="application/octet-stream", headers=headers)
