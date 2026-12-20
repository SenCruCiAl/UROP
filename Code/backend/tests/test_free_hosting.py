"""Free hosting: no Redis, no worker, no permanent disk; packages are published from a PC into the database."""
import hashlib
import io
import json
import zipfile

import pytest
from test_api import GLB, auth, env, make_zip  # noqa: F401  (env is a fixture)

from app.api.v1 import admin, content
from app.core import ratelimit
from app.core.config import Settings
from app.db.models import PackageObject, Simulation, User
from scripts.publish_cloud import publish


@pytest.fixture
def no_redis(env, monkeypatch):  # noqa: F811
    import app.main as main

    s = env.settings.model_copy(update={"redis_url": ""})
    for module in (admin, content, main, ratelimit):
        monkeypatch.setattr(module, "get_settings", lambda: s)
    return env


def _package(tmp_path, **kw):
    d = tmp_path / "pkg"
    with zipfile.ZipFile(io.BytesIO(make_zip(**kw))) as z:
        z.extractall(d)
    return d


def _publish(env, d):  # noqa: F811
    with env.SL() as db:
        user = db.query(User).filter_by(email="admin@a.test").one()
        if db.get(Simulation, "endo.molar") is None:
            db.add(Simulation(id="endo.molar", title="Molar", org_id=user.org_id))
            db.commit()
        return publish(db, env.settings, d, user)


def test_published_package_downloads_from_database_again_after_disk_is_wiped(env, tmp_path):  # noqa: F811
    d = _package(tmp_path)
    assert _publish(env, d).startswith("published")
    assert _publish(env, d).startswith("already online")

    h, sha = auth(env.client, "trainee@a.test"), hashlib.sha256(GLB).hexdigest()
    url = f"/api/v1/packages/objects/{sha}"
    stored = env.settings.object_store_dir / sha
    assert not stored.exists()
    assert env.client.get(url, headers=h).content == GLB
    stored.unlink()  # the host restarted
    r = env.client.get(url, headers={**h, "Range": "bytes=10-"})
    assert r.status_code == 206 and r.content == GLB[10:]
    assert env.client.get(url, headers=auth(env.client, "trainee@b.test")).status_code == 404  # other organisation
    assert env.client.get(url).status_code == 401


def test_changed_package_needs_a_new_version(env, tmp_path):  # noqa: F811
    d = _package(tmp_path)
    _publish(env, d)
    m = json.loads((d / "manifest.json").read_text())
    (d / "manifest.json").write_text(json.dumps({**m, "title": "Changed"}))
    with pytest.raises(SystemExit, match="new version number"):
        _publish(env, d)


def test_bad_package_is_not_published_and_can_be_fixed(env, tmp_path):  # noqa: F811
    d = _package(tmp_path)
    (d / "models/tooth.glb").write_bytes(b"corrupt")
    with pytest.raises(SystemExit, match="refused"):
        _publish(env, d)
    (d / "models/tooth.glb").write_bytes(GLB)
    assert _publish(env, d).startswith("published")
    with env.SL() as db:
        assert db.query(PackageObject).count() == 1


def test_server_without_redis(no_redis):
    c = no_redis.client
    assert c.get("/readyz").json() == {"status": "ready"}
    h = auth(c, "admin@a.test")
    assert set(c.get("/api/v1/admin/system", headers=h).json()) == {"database"}
    assert c.get("/api/v1/admin/usage", headers=h).status_code == 200
    assert ratelimit.get_rate_limiter() is ratelimit.get_rate_limiter()  # counts must survive between requests
    with pytest.raises(Exception, match="uploads are off"):
        content.get_ingest_queue()


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_host_database_url_gets_the_driver(scheme):
    s = Settings(jwt_secret="x" * 40, database_url=f"{scheme}://u:p@h/db?sslmode=require")
    assert s.database_url == "postgresql+psycopg://u:p@h/db?sslmode=require"
