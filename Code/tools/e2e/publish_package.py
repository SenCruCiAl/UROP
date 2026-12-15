"""Upload + publish a built package folder as the content manager, then check the signed manifest.

    Code/backend/.venv/Scripts/python Code/tools/e2e/publish_package.py PACKAGE_DIR [--api http://127.0.0.1:8010/api/v1]

Also publishes real content, e.g. Simulations/packages/endo.root-canal-access (folder holding manifest.json). Only `e2e.*` ids get
a placeholder catalogue entry created here; any other id must already exist (seeded: python -m scripts.seed_dev).
If the package lists procedure.json, the backend's procedure summary must come back non-null.

Credentials come from Code/backend/.env (SF_SEED_ADMIN_*; that seed user is org_admin + content_manager); nothing
secret is printed. Idempotent: an already published version is only re-checked. Exit 0 only if the manifest
served by the backend equals the local one and manifest.sig verifies against Code/app-core/config/package-signing-public.pem.
"""
import argparse
import base64
import io
import json
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from cryptography.hazmat.primitives.serialization import load_pem_public_key

ROOT = Path(__file__).resolve().parents[3]


def env_file(path: Path) -> dict[str, str]:
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def call(api, method, path, token=None, body=None, ctype="application/json"):
    data = json.dumps(body).encode() if isinstance(body, dict) else body
    req = urllib.request.Request(api + path, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", ctype)
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def create_placeholder(api, tok, m):
    sim_id = m["id"]
    st, _ = call(api, "POST", "/content/simulations", tok, {
        "id": sim_id, "title": m["title"], "description": "Placeholder package for the end-to-end pipeline test. Not anatomy.",
        "anatomicalRegion": m.get("anatomicalRegion"), "procedureCategory": m.get("procedureCategory"), "level": "test",
        "hardware": ["desktop"], "interactionModes": ["mouse"], "limitations": ["Placeholder cube only; no simulation content."]})
    assert st in (201, 409), st
    return st


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("package_dir", type=Path)
    ap.add_argument("--api", default="http://127.0.0.1:8010/api/v1")
    a = ap.parse_args()
    if not (a.package_dir / "manifest.json").is_file():
        print(f"FAIL no manifest.json in {a.package_dir}: build it with Simulations/pipeline/packager/build_package.py first")
        return 1
    manifest_bytes = (a.package_dir / "manifest.json").read_bytes()
    m = json.loads(manifest_bytes)
    sim_id, ver = m["id"], m["version"]
    env = env_file(ROOT / "Code" / "backend" / ".env")

    st, b = call(a.api, "POST", "/auth/login", body={"email": env["SF_SEED_ADMIN_EMAIL"], "password": env["SF_SEED_ADMIN_PASSWORD"]})
    assert st == 200, f"login failed: {st}"
    tok = json.loads(b)["accessToken"]
    print("login content_manager: 200")

    if not sim_id.startswith("e2e."):  # real content: catalogue text comes from the seed, never from this script
        st, _ = call(a.api, "GET", f"/simulations/{sim_id}", tok)
        if st != 200:
            print(f"FAIL catalogue entry {sim_id} missing ({st}): run the seed (python -m scripts.seed_dev) first")
            return 1
    else:
        st = create_placeholder(a.api, tok, m)
    print("catalogue entry:", st)

    def version_status():
        st, b = call(a.api, "GET", f"/simulations/{sim_id}", tok)
        vs = [v for v in json.loads(b).get("versions", []) if v["version"] == ver] if st == 200 else []
        return vs[0] if vs else None

    v = version_status()
    if v is None or v["status"] == "failed":
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(a.package_dir / "manifest.json", "manifest.json")
            for f in m["files"]:
                z.write(a.package_dir / f["path"], f["path"])
        st, b = call(a.api, "PUT", f"/content/simulations/{sim_id}/versions/{ver}/package", tok, buf.getvalue(), "application/zip")
        print("upload:", st, json.loads(b).get("status"))
        assert st == 202, b
        for _ in range(60):  # worker ingests + signs
            v = version_status()
            if v and v["status"] in ("ready", "failed", "published"):
                break
            time.sleep(1)
        print("ingest:", v and v["status"], v and v.get("error"))
    if v["status"] == "ready":
        st, b = call(a.api, "POST", f"/content/simulations/{sim_id}/versions/{ver}/publish", tok)
        print("publish:", st, json.loads(b).get("status"))
        assert st == 200, b
    elif v["status"] != "published":
        print("FAIL version status", v["status"], v.get("error"))
        return 1

    st, served = call(a.api, "GET", f"/packages/{sim_id}/{ver}/manifest", tok)
    st2, sig = call(a.api, "GET", f"/packages/{sim_id}/{ver}/manifest.sig", tok)
    print("GET manifest:", st, "GET manifest.sig:", st2)
    assert st == 200 and st2 == 200
    assert json.loads(served) == m, "served manifest differs from the local manifest"
    key = load_pem_public_key((ROOT / "Code" / "app-core" / "config" / "package-signing-public.pem").read_bytes())
    key.verify(base64.b64decode(sig.strip()), served)  # raises InvalidSignature
    print(f"signature OK (Ed25519, desktop public key) for {sim_id}@{ver}")

    if any(f["path"] == "procedure.json" for f in m["files"]):
        proc = version_status().get("procedure")
        assert proc, "package lists procedure.json but the backend returned no procedure summary"
        print(f"procedure OK: {len(proc['steps'])} steps, {len(proc['metrics'])} metrics, status {proc['validationStatus']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
