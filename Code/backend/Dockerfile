FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1

RUN groupadd --system --gid 10001 app && useradd --system --uid 10001 --gid app --home /srv app \
 && mkdir -p /data/objects /data/staging && chown -R app:app /data

WORKDIR /srv
# Build context is Code/ (see docker-compose.yml), so the migrations in Code/database can be copied too.
COPY backend/pyproject.toml ./
COPY backend/app ./app
RUN pip install .

COPY database ./database
COPY backend/scripts ./scripts

USER app
EXPOSE 8000
# SIGTERM: stop accepting, give in-flight requests up to 20 s, then exit.
# Container only reachable through the reverse proxy; trust its X-Forwarded-For for audit IPs.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*", "--timeout-graceful-shutdown", "20"]
