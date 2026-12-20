"""Package ingest: verify an uploaded package zip against its manifest, store files
content-addressed, sign the manifest. Runs in the Celery worker (app.worker.tasks)."""
import hashlib
import json
import logging
import os
import tempfile
import uuid
import zipfile
from functools import cache
from pathlib import Path

from jsonschema import Draft202012Validator
from sqlalchemy.orm import Session

from app import manifest_rules as mr
from app.core.audit import audit
from app.core.config import Settings
from app.core.security import sign_manifest
from app.db.models import ObjectBlob, PackageObject, Simulation, SimulationVersion

log = logging.getLogger(__name__)


class IngestError(Exception):
    pass


def object_path(settings: Settings, sha256: str) -> Path:
    return settings.object_store_dir / sha256


def restore_object(db: Session, settings: Settings, sha256: str) -> bool:
    """Copy a file kept in the database (ObjectBlob) to the object store; False if it is not there."""
    blob = db.get(ObjectBlob, sha256)
    if blob is None:
        return False
    settings.object_store_dir.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=settings.object_store_dir, prefix=".restore-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(blob.data)
        os.replace(tmp, object_path(settings, sha256))  # atomic: a parallel download never sees half a file
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return True


def _store_member(settings: Settings, zf: zipfile.ZipFile, info: zipfile.ZipInfo, listed: dict) -> None:
    dest = object_path(settings, listed["sha256"])
    settings.object_store_dir.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=settings.object_store_dir, prefix=".ingest-")
    try:
        with zf.open(info) as src, os.fdopen(fd, "wb") as sink:
            sha, size = mr.hash_stream(src, limit=listed["size"], sink=sink)
        err = mr.check_file(listed, sha, size)
        if err:
            raise IngestError(err)
        os.replace(tmp, dest)  # atomic; identical content if the object already existed
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


PROCEDURE_NAME = "procedure.json"


@cache
def _procedure_validator() -> Draft202012Validator:
    schema = json.loads((Path(__file__).resolve().parents[1] / "procedure-definition.schema.json").read_text("utf-8"))
    return Draft202012Validator(schema)


def procedure_summary(raw: bytes) -> dict:
    """Validate procedure.json against the contract schema; return what the catalogue shows. Raises IngestError."""
    try:
        doc = json.loads(raw)
    except ValueError as e:
        raise IngestError(f"{PROCEDURE_NAME}: not valid JSON: {e}") from None
    errors = sorted(_procedure_validator().iter_errors(doc), key=lambda e: list(e.absolute_path))
    if errors:
        raise IngestError("; ".join(
            f"{PROCEDURE_NAME} {'/'.join(map(str, e.absolute_path)) or '(root)'}: {e.message}" for e in errors[:10]))
    return {
        "title": doc["title"],
        "validationStatus": doc["validationStatus"],
        "disclaimer": doc.get("disclaimer"),
        "steps": [{"id": s["id"], "title": s["title"], "goal": s["goal"]} for s in doc["steps"]],
        "instruments": [{"id": i["id"], "name": i["name"]} for i in doc["instruments"]],
        "metrics": [{"id": m["id"], "name": m["name"], "unit": m["unit"]} for m in doc["metrics"]],
        "errors": [{"id": e["id"], "name": e["name"]} for e in doc.get("errors", [])],
    }


def _verify_and_store(settings: Settings, zip_path: Path, version: SimulationVersion) -> tuple[bytes, dict, dict | None]:
    try:
        zf = zipfile.ZipFile(zip_path)
    except zipfile.BadZipFile as e:
        raise IngestError(f"not a zip file: {e}") from None
    with zf:
        members: dict[str, zipfile.ZipInfo] = {}
        for info in zf.infolist():
            if info.is_dir():
                continue
            err = mr.check_path(info.filename)
            if err:
                raise IngestError(f"zip entry {err}")
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise IngestError(f"{info.filename}: symlinks not allowed")
            if info.filename in members:
                raise IngestError(f"{info.filename}: duplicate zip entry")
            members[info.filename] = info

        if mr.MANIFEST_NAME not in members or members[mr.MANIFEST_NAME].file_size > 4 * 1024 * 1024:
            raise IngestError("manifest.json missing at package root (or larger than 4 MiB)")
        raw = zf.read(members.pop(mr.MANIFEST_NAME))
        members.pop(mr.SIGNATURE_NAME, None)  # an uploaded signature is ignored; we sign
        manifest, errors = mr.parse_manifest(raw)
        if errors:
            raise IngestError("; ".join(errors))
        if (manifest["id"], manifest["version"]) != (version.simulation_id, version.version):
            raise IngestError("manifest id/version do not match the upload target")

        listed = {f["path"]: f for f in manifest["files"]}
        unlisted = members.keys() - listed.keys()
        missing = listed.keys() - members.keys()
        if unlisted or missing:
            raise IngestError(f"unlisted files: {sorted(unlisted)}; missing files: {sorted(missing)}")
        # Zip-bomb guard before anything is decompressed: zipfile never inflates past the
        # declared file_size, so declared == listed sizes and a capped total bound the disk use.
        for path, f in listed.items():
            if members[path].file_size != f["size"]:
                raise IngestError(f"{path}: zip size {members[path].file_size} != manifest {f['size']}")
        if sum(f["size"] for f in listed.values()) > settings.max_package_bytes:
            raise IngestError(f"unpacked size exceeds the {settings.max_package_bytes} byte limit")
        # Validate before storing anything; sizes are already bounded by the zip-bomb guard above.
        procedure = procedure_summary(zf.read(members[PROCEDURE_NAME])) if PROCEDURE_NAME in listed else None
        for path, f in listed.items():
            _store_member(settings, zf, members[path], f)
    return raw, manifest, procedure


def ingest(db: Session, settings: Settings, version_id: uuid.UUID, zip_path: Path) -> SimulationVersion:
    """Verify every file hash/size and path against the manifest, then sign it.
    Leaves the version `ready` (or `failed` with the reason). Commits."""
    version = db.get(SimulationVersion, version_id)
    if version is None or version.status != "processing":
        raise IngestError(f"version {version_id} is not awaiting ingest")
    org_id = db.get(Simulation, version.simulation_id).org_id
    try:
        raw, manifest, version.procedure = _verify_and_store(settings, zip_path, version)
        version.manifest = raw.decode("utf-8")
        version.manifest_sig = sign_manifest(settings, raw)
        version.manifest_sha256 = hashlib.sha256(raw).hexdigest()
        version.min_runtime = manifest["minRuntime"]
        version.validation_status = manifest["validation"]["status"]
        version.status = "ready"
        db.add_all(
            PackageObject(version_id=version.id, path=f["path"], sha256=f["sha256"], size=f["size"], kind=f["kind"])
            for f in manifest["files"]
        )
        audit(db, "package.ingest_ok", org_id=org_id, target_type="simulation_version", target_id=version.id)
    except Exception as e:  # any failure (bad package, missing signing key, disk) -> version failed, not stuck
        db.rollback()
        version = db.get(SimulationVersion, version_id)
        reason = str(e) if isinstance(e, IngestError) else f"internal error: {type(e).__name__}"
        log.log(logging.WARNING if isinstance(e, IngestError) else logging.ERROR, "ingest %s failed: %s", version_id, e)
        version.status, version.error = "failed", reason[:4000]
        audit(db, "package.ingest_failed", org_id=org_id, target_type="simulation_version",
              target_id=version.id, error=reason[:500])
    db.commit()
    zip_path.unlink(missing_ok=True)
    return version
