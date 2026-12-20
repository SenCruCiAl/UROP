"""Publish to the free online database from this PC: tables, accounts, catalogue and Simulations/packages/*.

Run by double-clicking "Code/Publish Online.cmd" (or: python -m scripts.publish_cloud). Safe to run again: what is already
online is left alone. The signing key and the passwords in .env stay on this PC; only password hashes are uploaded.
The database address is asked for once and kept in .secrets/cloud_database_url.txt (never committed).
"""
import hashlib
import json
import os
import sys
import tempfile
import zipfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parents[1]
URL_FILE = BACKEND / ".secrets" / "cloud_database_url.txt"


def publish(db, settings, package_dir: Path, user) -> str:
    """Store one package's files in the database, sign its manifest and publish it. Returns what happened."""
    from app.db.models import ObjectBlob, SimulationVersion, utcnow
    from app.services.packages import ingest

    raw = (package_dir / "manifest.json").read_bytes()
    m = json.loads(raw)
    name = f"{m['id']} {m['version']}"
    v = db.query(SimulationVersion).filter_by(simulation_id=m["id"], version=m["version"]).one_or_none()
    if v is not None and v.status == "published":
        if v.manifest_sha256 != hashlib.sha256(raw).hexdigest():
            raise SystemExit(f"{name} is already online with different files. Give the changed package a new version number.")
        return f"already online: {name}"
    if v is None:
        v = SimulationVersion(simulation_id=m["id"], version=m["version"], created_by=user.id)
        db.add(v)
    if v.status != "ready":
        v.status, v.error = "processing", None
        db.commit()
        with tempfile.TemporaryDirectory() as tmp:
            zip_path = Path(tmp) / "package.zip"
            with zipfile.ZipFile(zip_path, "w") as z:
                z.writestr("manifest.json", raw)
                for f in m["files"]:
                    z.write(package_dir / f["path"], f["path"])
            local = settings.model_copy(update={"object_store_dir": Path(tmp) / "objects"})
            for f in m["files"]:  # before ingest, so a version is never ready without its files
                data = (package_dir / f["path"]).read_bytes()
                db.merge(ObjectBlob(sha256=hashlib.sha256(data).hexdigest(), data=data))
            db.commit()
            v = ingest(db, local, v.id, zip_path)
    if v.status != "ready":
        raise SystemExit(f"{name} was refused: {v.error}")
    v.status, v.published_by, v.published_at = "published", user.id, utcnow()
    db.commit()
    return f"published: {name}"


def main() -> int:
    os.chdir(BACKEND)
    for line in (BACKEND / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, value = line.split("=", 1)
            os.environ[k.strip()] = value.strip()
    url = URL_FILE.read_text(encoding="utf-8").strip() if URL_FILE.is_file() else ""
    if not url:
        url = input("Paste the Neon connection string here, then press Enter:\n> ").strip().removeprefix("psql").strip(" '\"")
        if not url.startswith("postgres"):
            print("That does not look right. It should start with postgresql://")
            return 1
    os.environ.update(SF_DATABASE_URL=url, SF_REDIS_URL="", SF_ENVIRONMENT="dev",  # "dev" only lets seed_dev run here
                      SF_SIGNING_KEY_PATH=str(BACKEND / ".secrets" / "manifest_signing_key.pem"))

    from alembic import command
    from alembic.config import Config
    from sqlalchemy.exc import OperationalError

    from app.core.config import get_settings
    from app.db.models import User
    from app.db.session import get_sessionmaker
    from app.services.maintenance import purge_expired_refresh_tokens
    from scripts import seed_dev

    print("Connecting and preparing the database...")
    try:
        command.upgrade(Config(str(ROOT / "Code" / "database" / "alembic.ini")), "head")
    except OperationalError:
        print("Could not connect. Check the internet connection and that the whole connection string was copied.")
        print(f"To paste it again, empty this file: {URL_FILE}" if URL_FILE.is_file() else "Run this again to retry.")
        return 1
    URL_FILE.write_text(url, encoding="utf-8")
    if seed_dev.main():
        return 1
    with get_sessionmaker()() as db:
        purge_expired_refresh_tokens(db)
        user = db.query(User).filter_by(email=os.environ["SF_SEED_ADMIN_EMAIL"].strip().lower()).one()
        for manifest in sorted((ROOT / "Simulations" / "packages").glob("*/manifest.json")):
            print(publish(db, get_settings(), manifest.parent, user), flush=True)
    print("\nDone. Everything is online.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
