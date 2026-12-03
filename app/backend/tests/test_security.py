"""Security regression tests (S2 security pass). Reuses the API test fixture."""
import hashlib
import io
import json
import uuid
import zipfile
from datetime import timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import select

from test_api import GLB, PW, auth, env, login, publish_package  # noqa: F401  (env is a fixture)

from app.core.config import Settings
from app.db.models import AuditLog, utcnow


def _deflated_zip(payload: bytes) -> bytes:
    manifest = {
        "schema": 1, "id": "endo.molar", "version": "1.0.0", "title": "Molar", "minRuntime": "0.1.0",
        "entry": {"kind": "gltf", "path": "models/tooth.glb"},
        "files": [{"path": "models/tooth.glb", "sha256": hashlib.sha256(payload).hexdigest(),
                   "size": len(payload), "kind": "model"}],
        "validation": {"status": "draft"}, "source": {"tool": "blender"},
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(manifest))
        z.writestr("models/tooth.glb", payload)
    return buf.getvalue()


def test_ingest_rejects_unpacked_size_over_limit(env):
    """Zip bomb: a small upload that inflates past max_package_bytes must fail before decompressing."""
    c, h = env.client, auth(env.client, "admin@a.test")
    env.settings.max_package_bytes = 50_000
    body = _deflated_zip(b"\0" * 500_000)
    assert len(body) < 50_000
    c.post("/api/v1/content/simulations", headers=h, json={"id": "endo.molar", "title": "Molar"})
    r = c.put("/api/v1/content/simulations/endo.molar/versions/1.0.0/package", headers=h, content=body)
    assert r.json()["status"] == "failed" and "unpacked" in r.json()["error"]
    assert not list((env.settings.object_store_dir).glob("[0-9a-f]*"))


def test_range_header_with_huge_number_is_ignored(env):
    c, h = env.client, auth(env.client, "admin@a.test")
    publish_package(env, h)
    sha = hashlib.sha256(GLB).hexdigest()
    r = c.get(f"/api/v1/packages/objects/{sha}", headers={**h, "Range": "bytes=" + "9" * 5000 + "-"})
    assert r.status_code == 200 and r.content == GLB


def test_access_token_requires_issuer_and_audience(env):
    c = env.client
    assert c.get("/api/v1/me", headers=auth(c, "trainee@a.test")).status_code == 200
    user_id = c.get("/api/v1/me", headers=auth(c, "trainee@a.test")).json()["id"]
    now = utcnow()
    forged = jwt.encode({"sub": user_id, "typ": "access", "iat": now, "exp": now + timedelta(minutes=5)},
                        env.settings.jwt_secret.get_secret_value(), algorithm="HS256")
    assert c.get("/api/v1/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_jwt_algorithm_is_pinned_to_hmac():
    with pytest.raises(ValidationError):
        Settings(jwt_secret="s" * 40, jwt_algorithm="none")


def test_security_headers_and_no_store(env):
    r = env.client.get("/api/v1/me", headers=auth(env.client, "trainee@a.test"))
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["cache-control"] == "no-store"
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]


def test_openapi_hidden_outside_dev(monkeypatch):
    import app.main as main

    monkeypatch.setattr(main, "get_settings", lambda: Settings(jwt_secret="s" * 40, environment="prod"))
    c = TestClient(main.create_app())
    assert c.get("/openapi.json").status_code == 404
    assert "strict-transport-security" in c.get("/healthz").headers


def test_account_lockout_across_ips(env):
    """Per-account limit: distributed guessing from many IPs locks the account for the window."""
    app = env.client.app
    codes = []
    for i in range(4):  # 4 IPs x 3 attempts, each IP within its per-ip+email limit of 3
        ipc = TestClient(app, client=(f"10.0.0.{i}", 1234))
        codes += [login(ipc, "trainee@a.test", "wrong").status_code for _ in range(3)]
    assert codes[:9] == [401] * 9 and codes[9:] == [429] * 3  # account limit = 3 x login_max_attempts
    fresh = TestClient(app, client=("10.0.0.99", 1234))
    assert login(fresh, "trainee@a.test", PW).status_code == 429


def test_json_body_size_limit(env):
    h = auth(env.client, "trainee@a.test")
    big = {"events": [{"seq": 0, "t": 0, "name": "x", "data": {"blob": "a" * (env.settings.max_json_body_bytes + 1)}}]}
    r = env.client.post(f"/api/v1/sessions/{uuid.uuid4()}/events", headers=h, json=big)
    assert r.status_code == 413


def _session(env):
    c, h = env.client, auth(env.client, "admin@a.test")
    publish_package(env, h)
    c.post("/api/v1/content/simulations/endo.molar/versions/1.0.0/publish", headers=h)
    th = auth(c, "trainee@a.test")
    s = c.post("/api/v1/sessions", headers=th, json={"simulationId": "endo.molar", "version": "1.0.0"}).json()
    return th, s["id"]


def test_event_seq_out_of_range_is_422(env):
    th, sid = _session(env)
    r = env.client.post(f"/api/v1/sessions/{sid}/events", headers=th,
                        json={"events": [{"seq": 2**70, "t": 0, "name": "x"}]})
    assert r.status_code == 422


def test_reading_another_users_session_is_audited(env):
    c = env.client
    th, sid = _session(env)
    ih = auth(c, "instructor@a.test")
    assert c.get(f"/api/v1/sessions/{sid}", headers=ih).status_code == 200
    assert c.get("/api/v1/sessions", headers=ih).status_code == 200
    c.get(f"/api/v1/sessions/{sid}", headers=th)  # own read: not audited
    with env.SL() as db:
        rows = db.scalars(select(AuditLog).where(AuditLog.action.in_(("session.read", "session.list")))).all()
    assert sorted(r.action for r in rows) == ["session.list", "session.read"]
