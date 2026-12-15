"""API tests: FastAPI TestClient + SQLite + in-memory rate limiter + synchronous ingest.
No Redis, Postgres or Celery needed. Requires the project deps (pip install -e .[dev])."""
import base64
import hashlib
import io
import json
import os
import zipfile
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
os.environ.setdefault("SF_JWT_SECRET", "test-secret-" + "x" * 40)

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, select  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.api.v1.content import get_ingest_queue  # noqa: E402
from app.core.config import Settings, get_settings  # noqa: E402
from app.core.ratelimit import MemoryRateLimiter, get_rate_limiter  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.models import AuditLog, Base, Organisation, SimulationVersion, UsageDaily, User  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.services import maintenance, packages  # noqa: E402

PW = "correct horse battery staple"
GLB = b"glTF-binary-test-content" * 100
PROCEDURE = (Path(__file__).parent / "fixtures" / "procedure.json").read_bytes()


@pytest.fixture
def env(tmp_path):
    key = Ed25519PrivateKey.generate()
    key_path = tmp_path / "signing.pem"
    key_path.write_bytes(key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()))
    settings = Settings(
        jwt_secret="test-secret-" + "x" * 40,
        signing_key_path=key_path,
        object_store_dir=tmp_path / "objects",
        staging_dir=tmp_path / "staging",
        login_max_attempts=3,
    )
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    SL = sessionmaker(engine, expire_on_commit=False)

    def db_dep():
        with SL() as db:
            yield db

    def queue(version_id, path):
        with SL() as db:
            packages.ingest(db, settings, version_id, path)

    app = create_app()
    limiter = MemoryRateLimiter()
    app.dependency_overrides.update({
        get_db: db_dep,
        get_settings: lambda: settings,
        get_rate_limiter: lambda: limiter,
        get_ingest_queue: lambda: queue,
    })

    with SL() as db:
        orgs = [Organisation(name="Org A"), Organisation(name="Org B")]
        db.add_all(orgs)
        db.flush()
        for email, org, roles in [
            ("admin@a.test", orgs[0], ["org_admin", "content_manager"]),
            ("trainee@a.test", orgs[0], ["trainee"]),
            ("instructor@a.test", orgs[0], ["instructor"]),
            ("trainee@b.test", orgs[1], ["trainee"]),
        ]:
            db.add(User(org_id=org.id, email=email, display_name=email, roles=roles, password_hash=hash_password(PW)))
        db.commit()

    class Env:
        pass

    e = Env()
    e.client, e.SL, e.settings, e.public_key = TestClient(app), SL, settings, key.public_key()
    return e


def login(client, email, password=PW):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def auth(client, email):
    r = login(client, email)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['accessToken']}"}


def make_zip(manifest_over=None, files=None, extra=None):
    files = files if files is not None else {"models/tooth.glb": GLB}
    manifest = {
        "schema": 1, "id": "endo.molar", "version": "1.0.0", "title": "Molar", "minRuntime": "0.1.0",
        "entry": {"kind": "gltf", "path": "models/tooth.glb"},
        "files": [{"path": p, "sha256": hashlib.sha256(b).hexdigest(), "size": len(b),
                   "kind": "config" if p.endswith(".json") else "model"} for p, b in files.items()],
        "validation": {"status": "draft"}, "source": {"tool": "blender"},
    }
    manifest.update(manifest_over or {})
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("manifest.json", json.dumps(manifest, indent=2))
        for p, b in {**files, **(extra or {})}.items():
            z.writestr(p, b)
    return buf.getvalue()


def publish_package(env, h, version="1.0.0", **kw):
    c = env.client
    c.post("/api/v1/content/simulations", headers=h, json={"id": "endo.molar", "title": "Molar access"})
    r = c.put(f"/api/v1/content/simulations/endo.molar/versions/{version}/package", headers=h,
              content=make_zip({"version": version}, **kw))
    assert r.status_code == 202, r.text
    return r


# --- auth -------------------------------------------------------------------------------------

def test_login_and_me(env):
    h = auth(env.client, "Trainee@A.test ")
    me = env.client.get("/api/v1/me", headers=h).json()
    assert me["roles"] == ["trainee"] and me["organisation"]["name"] == "Org A"


def test_login_wrong_password_and_rate_limit(env):
    for _ in range(3):
        assert login(env.client, "trainee@a.test", "nope").status_code == 401
    assert login(env.client, "trainee@a.test").status_code == 429
    assert login(env.client, "nobody@a.test", "x").status_code == 401  # other key, not limited


def test_refresh_rotation_and_reuse_revokes_family(env):
    c = env.client
    rt1 = login(c, "trainee@a.test").json()["refreshToken"]
    rt2 = c.post("/api/v1/auth/refresh", json={"refreshToken": rt1}).json()["refreshToken"]
    assert c.post("/api/v1/auth/refresh", json={"refreshToken": rt1}).status_code == 401  # reuse
    assert c.post("/api/v1/auth/refresh", json={"refreshToken": rt2}).status_code == 401  # family revoked
    with env.SL() as db:
        assert db.scalar(select(AuditLog).where(AuditLog.action == "auth.refresh_reuse_detected"))


def test_logout_revokes(env):
    c = env.client
    tok = login(c, "trainee@a.test").json()
    h = {"Authorization": f"Bearer {tok['accessToken']}"}
    assert c.post("/api/v1/auth/logout", headers=h, json={"refreshToken": tok["refreshToken"]}).status_code == 204
    assert c.post("/api/v1/auth/refresh", json={"refreshToken": tok["refreshToken"]}).status_code == 401


def test_role_checks(env):
    c = env.client
    assert c.get("/api/v1/admin/users").status_code == 401
    h = auth(c, "trainee@a.test")
    for path in ("/api/v1/admin/users", "/api/v1/admin/audit", "/api/v1/admin/system", "/api/v1/admin/usage"):
        assert c.get(path, headers=h).status_code == 403
    assert c.post("/api/v1/content/simulations", headers=h, json={"id": "x", "title": "x"}).status_code == 403


def test_admin_scoped_to_org_and_deactivation(env):
    c = env.client
    h = auth(c, "admin@a.test")
    users = c.get("/api/v1/admin/users", headers=h).json()
    assert {u["email"] for u in users} == {"admin@a.test", "trainee@a.test", "instructor@a.test"}
    me = next(u for u in users if u["email"] == "admin@a.test")
    assert c.patch(f"/api/v1/admin/users/{me['id']}", headers=h, json={"roles": ["trainee"]}).status_code == 409
    t = next(u for u in users if u["email"] == "trainee@a.test")
    th = auth(c, "trainee@a.test")
    assert c.patch(f"/api/v1/admin/users/{t['id']}", headers=h, json={"isActive": False}).status_code == 200
    assert c.get("/api/v1/me", headers=th).status_code == 401
    audit = c.get("/api/v1/admin/audit", headers=h, params={"action": "admin.user_update"}).json()
    assert audit and audit[0]["ip"]


# --- packages -----------------------------------------------------------------------------------

def test_package_ingest_publish_download(env):
    c, h = env.client, auth(env.client, "admin@a.test")
    assert publish_package(env, h).json()["status"] == "ready"
    th = auth(c, "trainee@a.test")
    assert c.get("/api/v1/simulations", headers=th).json() == []  # not published yet
    assert c.post("/api/v1/content/simulations/endo.molar/versions/1.0.0/publish", headers=h).status_code == 200

    sims = c.get("/api/v1/simulations", headers=th, params={"q": "molar"}).json()
    assert sims[0]["latestVersion"] == "1.0.0"
    detail = c.get("/api/v1/simulations/endo.molar", headers=th).json()
    assert [v["version"] for v in detail["versions"]] == ["1.0.0"]

    raw = c.get("/api/v1/packages/endo.molar/1.0.0/manifest", headers=th).content
    sig = c.get("/api/v1/packages/endo.molar/1.0.0/manifest.sig", headers=th).text
    env.public_key.verify(base64.b64decode(sig), raw)  # raises if invalid

    sha = json.loads(raw)["files"][0]["sha256"]
    full = c.get(f"/api/v1/packages/objects/{sha}", headers=th)
    assert full.status_code == 200 and full.content == GLB
    part = c.get(f"/api/v1/packages/objects/{sha}", headers={**th, "Range": "bytes=10-19"})
    assert part.status_code == 206 and part.content == GLB[10:20]
    assert part.headers["content-range"] == f"bytes 10-19/{len(GLB)}"
    assert c.get(f"/api/v1/packages/objects/{sha}", headers={**th, "Range": f"bytes={len(GLB)}-"}).status_code == 416
    assert c.get(f"/api/v1/packages/objects/{sha}").status_code == 401

    other = auth(c, "trainee@b.test")
    assert c.get(f"/api/v1/packages/objects/{sha}", headers=other).status_code == 404
    assert c.get("/api/v1/simulations/endo.molar", headers=other).status_code == 404

    # immutability
    r = c.put("/api/v1/content/simulations/endo.molar/versions/1.0.0/package", headers=h, content=make_zip())
    assert r.status_code == 409
    with env.SL() as db:
        v = db.scalar(select(SimulationVersion))
        v.manifest = "{}"
        with pytest.raises(ValueError):
            db.commit()


@pytest.mark.parametrize("kw", [
    {"extra": {"stray.txt": b"x"}},
    {"manifest_over": {"files": [{"path": "models/tooth.glb", "sha256": "0" * 64, "size": len(GLB), "kind": "model"}]}},
    {"extra": {"../evil": b"x"}},
    {"manifest_over": {"version": "9.9.9"}},
])
def test_bad_package_fails(env, kw):
    c, h = env.client, auth(env.client, "admin@a.test")
    c.post("/api/v1/content/simulations", headers=h, json={"id": "endo.molar", "title": "Molar"})
    r = c.put("/api/v1/content/simulations/endo.molar/versions/1.0.0/package", headers=h, content=make_zip(**kw))
    assert r.json()["status"] == "failed" and r.json()["error"]
    assert c.post("/api/v1/content/simulations/endo.molar/versions/1.0.0/publish", headers=h).status_code == 409


def test_procedure_summary_stored_and_exposed(env):
    c, h = env.client, auth(env.client, "admin@a.test")
    publish_package(env, h, files={"models/tooth.glb": GLB, "procedure.json": PROCEDURE})
    assert c.post("/api/v1/content/simulations/endo.molar/versions/1.0.0/publish", headers=h).status_code == 200
    v = c.get("/api/v1/simulations/endo.molar", headers=auth(c, "trainee@a.test")).json()["versions"][0]
    assert v["procedure"] == {
        "title": "Fixture procedure (test data, not clinical content)",
        "validationStatus": "draft",
        "disclaimer": "Test fixture. Not clinically reviewed.",
        "steps": [{"id": "first", "title": "First step", "goal": "Reach the first goal"},
                  {"id": "second", "title": "Second step", "goal": "Reach the second goal"}],
        "instruments": [{"id": "probe", "name": "Fixture probe"}],
        "metrics": [{"id": "elapsed", "name": "Elapsed time", "unit": "s"}],
        "errors": [{"id": "off-target", "name": "Off target"}],
    }


def test_package_without_procedure_has_null_procedure(env):
    c, h = env.client, auth(env.client, "admin@a.test")
    publish_package(env, h)
    assert c.get("/api/v1/simulations/endo.molar", headers=h).json()["versions"][0]["procedure"] is None


@pytest.mark.parametrize("bad", [
    b"{not json",
    json.dumps({**json.loads(PROCEDURE), "steps": []}).encode(),          # minItems 1
    json.dumps({**json.loads(PROCEDURE), "score": 100}).encode(),         # additionalProperties false
    json.dumps({**json.loads(PROCEDURE), "validationStatus": "approved"}).encode(),
])
def test_invalid_procedure_rejects_version(env, bad):
    c, h = env.client, auth(env.client, "admin@a.test")
    r = publish_package(env, h, files={"models/tooth.glb": GLB, "procedure.json": bad})
    assert r.json()["status"] == "failed" and "procedure.json" in r.json()["error"]
    assert c.post("/api/v1/content/simulations/endo.molar/versions/1.0.0/publish", headers=h).status_code == 409


def test_procedure_schema_matches_contract():
    root = Path(__file__).resolve().parents[2]
    assert (root / "backend" / "app" / "procedure-definition.schema.json").read_bytes() ==         (root / "contracts" / "procedure-definition.schema.json").read_bytes()


# --- sessions -----------------------------------------------------------------------------------

def test_session_lifecycle(env):
    c, h = env.client, auth(env.client, "admin@a.test")
    publish_package(env, h)
    c.post("/api/v1/content/simulations/endo.molar/versions/1.0.0/publish", headers=h)
    th = auth(c, "trainee@a.test")

    s = c.post("/api/v1/sessions", headers=th, json={"simulationId": "endo.molar", "version": "1.0.0",
                                                      "device": {"kind": "desktop"}}).json()
    assert s["status"] == "created" and s["simulationVersion"] == "1.0.0"
    url = f"/api/v1/sessions/{s['id']}"
    ev = [{"seq": i, "t": i * 100, "name": "step", "data": {"i": i}} for i in range(3)]
    r = c.post(f"{url}/events", headers=th, json={"events": ev}).json()
    assert r == {"accepted": 3, "duplicates": 0, "status": "in_progress"}
    r = c.post(f"{url}/events", headers=th, json={"events": ev + [{"seq": 3, "t": 400, "name": "x"}]}).json()
    assert r["accepted"] == 1 and r["duplicates"] == 3
    assert c.get(url, headers=th).json()["eventCount"] == 4

    # other users cannot write; instructor can read; other org cannot read
    assert c.post(f"{url}/events", headers=auth(c, "instructor@a.test"), json={"events": ev}).status_code == 404
    assert c.get(url, headers=auth(c, "instructor@a.test")).status_code == 200
    assert c.get(url, headers=auth(c, "trainee@b.test")).status_code == 404

    assert c.post(f"{url}/end", headers=th, json={"status": "interrupted"}).json()["status"] == "interrupted"
    assert c.post(f"{url}/end", headers=th, json={"status": "completed"}).status_code == 409
    resumed = c.post("/api/v1/sessions", headers=th, json={"simulationId": "endo.molar", "version": "1.0.0",
                                                            "resumedFromSessionId": s["id"]})
    assert resumed.status_code == 201 and resumed.json()["resumedFromId"] == s["id"]
    assert c.post(f"{url}/end", headers=th, json={"status": "aborted"}).json()["status"] == "aborted"
    assert c.post(f"{url}/events", headers=th, json={"events": ev}).status_code == 409

    with env.SL() as db:
        assert maintenance.aggregate_usage(db) == 1
        u = db.scalar(select(UsageDaily))
        assert (u.sessions_total, u.sessions_aborted) == (2, 1)
        actions = set(db.scalars(select(AuditLog.action)))
    assert {"session.create", "session.end", "package.publish", "package.upload", "auth.login"} <= actions


def test_session_events_paged_read(env):
    c, h = env.client, auth(env.client, "admin@a.test")
    publish_package(env, h)
    c.post("/api/v1/content/simulations/endo.molar/versions/1.0.0/publish", headers=h)
    th = auth(c, "trainee@a.test")
    s = c.post("/api/v1/sessions", headers=th, json={"simulationId": "endo.molar", "version": "1.0.0"}).json()
    url = f"/api/v1/sessions/{s['id']}/events"
    ev = [{"seq": i, "t": i * 10, "name": "step", "data": {"i": i}} for i in (2, 0, 1)]
    c.post(url, headers=th, json={"events": ev})

    assert c.get(url, headers=th).json() == [{"seq": i, "t": i * 10, "name": "step", "data": {"i": i}} for i in range(3)]
    assert [e["seq"] for e in c.get(f"{url}?limit=1&offset=1", headers=th).json()] == [1]
    assert c.get(url, headers=auth(c, "instructor@a.test")).status_code == 200
    assert c.get(url, headers=auth(c, "trainee@b.test")).status_code == 404
    with env.SL() as db:
        reads = db.scalars(select(AuditLog).where(AuditLog.action == "session.events_read")).all()
    assert len(reads) == 1 and reads[0].target_id == s["id"]  # owner's own reads are not audited


def test_session_requires_visible_version(env):
    th = auth(env.client, "trainee@a.test")
    r = env.client.post("/api/v1/sessions", headers=th, json={"simulationId": "nope", "version": "1.0.0"})
    assert r.status_code == 404


# --- app update check -------------------------------------------------------------------------

def test_app_latest_is_public_and_configurable(env):
    c = env.client
    r = c.get("/api/v1/app/latest", params={"platform": "win32-x64", "channel": "stable"})
    assert r.status_code == 200, r.text
    assert r.json() == {"version": "0.1.0", "minSupported": "0.1.0", "notesUrl": ""}
    assert c.get("/api/v1/app/latest", params={"platform": "win32-x64"}).status_code == 200  # channel defaults to stable

    env.settings.app_releases["win32-x64/beta"] = env.settings.app_releases["win32-x64/stable"].model_copy(
        update={"version": "0.2.0-beta.1", "notes_url": "https://example.test/notes"})
    r = c.get("/api/v1/app/latest", params={"platform": "win32-x64", "channel": "beta"})
    assert r.json() == {"version": "0.2.0-beta.1", "minSupported": "0.1.0", "notesUrl": "https://example.test/notes"}

    assert c.get("/api/v1/app/latest", params={"platform": "linux-arm64"}).status_code == 404
    assert c.get("/api/v1/app/latest").status_code == 422  # platform required
    assert c.get("/api/v1/app/latest", params={"platform": "../etc", "channel": "stable"}).status_code == 422
    assert c.get("/api/v1/app/latest", params={"platform": "win32-x64", "channel": "x" * 33}).status_code == 422


def test_seed_creates_separate_content_manager(env, monkeypatch):
    from types import SimpleNamespace

    from scripts import seed_dev

    monkeypatch.setattr(seed_dev, "get_settings", lambda: SimpleNamespace(environment="dev"))
    monkeypatch.setattr(seed_dev, "get_sessionmaker", lambda: env.SL)
    monkeypatch.setenv("SF_SEED_ADMIN_EMAIL", "seed-admin@a.test")
    monkeypatch.setenv("SF_SEED_ADMIN_PASSWORD", PW)
    monkeypatch.setenv("SF_SEED_CONTENT_EMAIL", "seed-content@a.test")
    monkeypatch.setenv("SF_SEED_CONTENT_PASSWORD", PW)
    assert seed_dev.main() == 0
    with env.SL() as db:
        assert db.scalar(select(User).where(User.email == "seed-content@a.test")).roles == ["content_manager"]
    assert seed_dev.main() == 0  # idempotent, catalogue entry included
    h = auth(env.client, "seed-content@a.test")
    sim = env.client.get("/api/v1/simulations/endo.root-canal-access", headers=h).json()
    assert sim["title"] == "Root canal: access and canal preparation (draft)" and sim["versions"] == []
    assert sim["procedureCategory"] == "Endodontics" and "AR (phone)" in sim["hardware"]


# --- liveness / readiness ---------------------------------------------------------------------

def test_healthz_is_liveness_only(env, monkeypatch):
    import app.main as main

    monkeypatch.setattr(main, "_redis_ping", lambda: (_ for _ in ()).throw(RuntimeError("down")))
    assert env.client.get("/healthz").json() == {"ok": True}


def test_readyz(env, monkeypatch):
    import app.main as main

    monkeypatch.setattr(main, "_redis_ping", lambda: True)
    assert env.client.get("/readyz").status_code == 200
    assert env.client.get("/readyz").json() == {"status": "ready"}

    monkeypatch.setattr(main, "_redis_ping", lambda: (_ for _ in ()).throw(ConnectionError("x")))
    r = env.client.get("/readyz")
    assert r.status_code == 503 and r.json() == {"status": "not_ready", "checks": {"db": "ok", "redis": "fail"}}

    monkeypatch.setattr(main, "_redis_ping", lambda: True)
    monkeypatch.setattr(main, "_db_ping", lambda db: (_ for _ in ()).throw(RuntimeError("x")))
    r = env.client.get("/readyz")
    assert r.status_code == 503 and r.json()["checks"] == {"db": "fail", "redis": "ok"}


def test_readyz_503_once_shutdown_started(env, monkeypatch):
    import app.main as main

    monkeypatch.setattr(main, "_redis_ping", lambda: True)
    app = env.client.app
    with TestClient(app) as c:
        assert c.get("/readyz").status_code == 200
    assert TestClient(app).get("/readyz").status_code == 503  # lifespan exit ran: drain
