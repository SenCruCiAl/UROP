from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery("surgiflow", broker=settings.redis_url, backend=settings.redis_url, include=["app.worker.tasks"])
celery_app.conf.update(
    task_acks_late=True,  # ingest is idempotent per version status; redeliver if a worker dies
    worker_prefetch_multiplier=1,
    task_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    beat_schedule={
        "aggregate-usage": {"task": "surgiflow.aggregate_usage", "schedule": 15 * 60},
        "purge-refresh-tokens": {"task": "surgiflow.purge_refresh_tokens", "schedule": 6 * 3600},
    },
)
