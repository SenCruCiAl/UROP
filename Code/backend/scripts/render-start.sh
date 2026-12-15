#!/bin/sh
# Render entrypoint (render.yaml). One container runs migrations, the Celery worker and the API because a Render
# disk attaches to a single service, and the API stages uploads that the worker ingests from the same /data.
# shortcut: API + worker share one instance; split them once package files move to object storage.
set -e
# Render gives postgres://...; SQLAlchemy needs the psycopg driver named in the scheme.
export SF_DATABASE_URL="$(printf '%s' "$DATABASE_URL" | sed -E 's#^postgres(ql)?://#postgresql+psycopg://#')"
export SF_REDIS_URL="$REDIS_URL"
mkdir -p /data/objects /data/staging
alembic -c database/alembic.ini upgrade head
# Demo accounts + catalogue rows, only when seed passwords are set in the Render dashboard (seed_dev is idempotent).
if [ -n "$SF_SEED_ADMIN_PASSWORD" ]; then python -m scripts.seed_dev; fi
celery -A app.worker.celery_app worker -B --loglevel=INFO --schedule /tmp/celerybeat-schedule &
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips "*" \
  --timeout-graceful-shutdown 20
