"""Thin Celery wrappers; the logic lives in app.services so the API tests can call it directly."""
import uuid
from pathlib import Path

from app.core.config import get_settings
from app.db.session import get_sessionmaker
from app.services import maintenance, packages
from app.worker.celery_app import celery_app


@celery_app.task(name="surgiflow.ingest_package")
def ingest_package(version_id: str, zip_path: str) -> str:
    with get_sessionmaker()() as db:
        return packages.ingest(db, get_settings(), uuid.UUID(version_id), Path(zip_path)).status


@celery_app.task(name="surgiflow.aggregate_usage")
def aggregate_usage() -> int:
    with get_sessionmaker()() as db:
        return maintenance.aggregate_usage(db)


@celery_app.task(name="surgiflow.purge_refresh_tokens")
def purge_refresh_tokens() -> int:
    with get_sessionmaker()() as db:
        return maintenance.purge_expired_refresh_tokens(db)
