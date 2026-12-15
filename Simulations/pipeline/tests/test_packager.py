import ast
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import build_package
import diff_packages
import verify_package
from common import PackageError, check_manifest, unsafe_path_reason

PIPELINE = Path(__file__).resolve().parents[1]
META = {"id": "endo.molar-access", "version": "1.0.0", "title": "Molar access", "min_runtime": "0.5.0",
        "entry": "molar.glb", "region": "Mandible", "category": "Endodontics", "validation_status": "draft"}


@pytest.fixture
def export(tmp_path):
    d = tmp_path / "export"
    (d / "textures").mkdir(parents=True)
    (d / "molar.glb").write_bytes(b"glTF-binary")
    (d / "textures" / "enamel.png").write_bytes(b"\x89PNG")
    (d / "export-info.json").write_text(json.dumps({"tool": "blender", "toolVersion": "4.2.0", "sourceFile": "molar.blend"}))
    return d


def build(d, **over):
    m = build_package.build_manifest(d, {**META, **over})
    build_package.write_manifest(d, m)
    return m


def test_manifest_matches_schema_rules(export):
    m = build(export)
    assert check_manifest(m) == []
    assert [f["path"] for f in m["files"]] == ["export-info.json", "molar.glb", "textures/enamel.png"]
    assert [f["kind"] for f in m["files"]] == ["config", "model", "texture"]
    assert m["entry"] == {"kind": "gltf", "path": "molar.glb"}
    assert m["source"] == {"tool": "blender", "toolVersion": "4.2.0", "sourceFile": "molar.blend"}
    assert m["anatomicalRegion"] == "Mandible" and m["validation"] == {"status": "draft"}
    schema = json.loads((PIPELINE.parents[1] / "Code" / "contracts" / "package-manifest.schema.json").read_text())
    assert set(m) <= set(schema["properties"]) and set(schema["required"]) <= set(m)
    # Rebuilding with manifest.json present does not list the manifest itself.
    assert build(export)["files"] == m["files"]


def test_clinician_reviewed_needs_reviewer_and_date(export):
    with pytest.raises(PackageError, match="reviewedBy"):
        build(export, validation_status="clinician-reviewed")
    m = build(export, validation_status="clinician-reviewed", reviewed_by="Dr A", review_date="2026-11-01")
    assert m["validation"] == {"status": "clinician-reviewed", "reviewedBy": "Dr A", "date": "2026-11-01"}


def test_entry_must_exist(export):
    with pytest.raises(PackageError, match="entry.path"):
        build(export, entry="missing.glb")


@pytest.mark.parametrize("bad", ["../x", "a/../b", "/abs", "C:/x", "a\\b", "a//b", "", "CON", "aux.txt", "a.",
                                 "a\x01b", "a\nb", "a\tb", "a\x1fb"])  # S4-06: control chars are not portable
def test_unsafe_paths(bad):
    assert unsafe_path_reason(bad)


@pytest.mark.skipif(os.name == "nt", reason="Windows cannot create the unportable name this test needs")
def test_refuses_unportable_file_name(export):
    (export / "a:b.png").write_bytes(b"x")
    with pytest.raises(PackageError, match="unsafe path"):
        build(export)


def test_refuses_symlinks(export, tmp_path):
    target = tmp_path / "outside.txt"
    target.write_text("secret")
    try:
        os.symlink(target, export / "link.txt")
    except (OSError, NotImplementedError):
        pytest.skip("symlinks not permitted for this user")
    with pytest.raises(PackageError, match="symlink"):
        build(export)
    assert verify_package.verify(export) != []


def test_verify_ok_then_detects_tamper_unlisted_missing(export):
    build(export)
    assert verify_package.verify(export) == []
    (export / "molar.glb").write_bytes(b"glTF-binarY")
    assert verify_package.verify(export) == ["hash mismatch: molar.glb"]
    (export / "molar.glb").write_bytes(b"glTF-binary!")
    assert verify_package.verify(export) == ["size mismatch: molar.glb"]
    (export / "molar.glb").write_bytes(b"glTF-binary")
    (export / "evil.dll").write_bytes(b"x")
    assert verify_package.verify(export) == ["unlisted file: evil.dll"]
    (export / "evil.dll").rename(export.parent / "evil.dll")
    (export / "textures" / "enamel.png").rename(export.parent / "enamel.png")
    assert verify_package.verify(export) == ["missing file: textures/enamel.png"]


def test_verify_rejects_traversal_in_manifest(export):
    m = build(export)
    m["files"].append({"path": "../escape.txt", "sha256": "0" * 64, "size": 0, "kind": "other"})
    (export / "manifest.json").write_text(json.dumps(m))
    assert any("bad segment" in e for e in verify_package.verify(export))


def test_signature_not_checked_without_cryptography(export, tmp_path):
    build(export)
    (export / "manifest.sig").write_text("AAAA")
    ok, msg = verify_package.check_signature(export, b"-----BEGIN PUBLIC KEY-----\n")
    try:
        import cryptography  # noqa: F401
    except ImportError:
        assert ok is None and "NOT checked" in msg
    else:
        assert ok is False


def test_diff(export, tmp_path):
    old = build(export)
    (export / "molar.glb").write_bytes(b"glTF-binary-v2")
    (export / "textures" / "dentin.png").write_bytes(b"\x89PNG")  # same bytes as enamel: no new object
    (export / "export-info.json").rename(tmp_path / "moved.json")
    new = build(export, version="1.1.0")
    d = diff_packages.diff(old, new)
    assert d["added"] == ["textures/dentin.png"]
    assert d["changed"] == ["molar.glb"]
    assert d["removed"] == ["export-info.json"]
    assert d["unchanged"] == 1
    assert d["downloadObjects"] == 1 and d["downloadBytes"] == len(b"glTF-binary-v2")


def test_clis_end_to_end(export):
    py = sys.executable
    pk = PIPELINE / "packager"
    r = subprocess.run([py, str(pk / "build_package.py"), str(export), "--id", "endo.molar-access", "--version", "1.0.0",
                        "--title", "Molar", "--min-runtime", "0.5.0", "--entry", "molar.glb"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    assert r.returncode == 0, r.stderr
    r = subprocess.run([py, str(pk / "verify_package.py"), str(export)], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    assert r.returncode == 0 and "package VALID" in r.stdout and "signature not checked" in r.stdout
    r = subprocess.run([py, str(pk / "diff_packages.py"), str(export), str(export / "manifest.json"), "--json"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    assert r.returncode == 0 and json.loads(r.stdout)["changed"] == []
    r = subprocess.run([py, str(pk / "build_package.py"), str(export), "--id", "Bad_Id", "--version", "1.0.0",
                        "--title", "x", "--min-runtime", "0.5.0", "--entry", "molar.glb"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    assert r.returncode == 2


def test_blender_addon_is_valid_python_with_required_parts():
    src = (PIPELINE / "blender" / "surgiflow_export.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    names = {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    assert {"register", "unregister", "validate_scene", "SURGIFLOW_OT_validate", "SURGIFLOW_OT_export"} <= names
    for needle in ('export_format="GLB"', "export_yup=True", "export_apply=True", "export-info.json", "BSDF_PRINCIPLED"):
        assert needle in src


def test_reserved_names_any_case(export):
    # S4-07: "MANIFEST.JSON" aliases manifest.json on Windows.
    m = build(export)
    m["files"].append({"path": "MANIFEST.JSON", "sha256": "0" * 64, "size": 0, "kind": "config"})
    assert any("reserved name" in e for e in check_manifest(m))


def test_deeply_nested_manifest_is_reported_not_raised(export):
    # S4-08: the json recursion limit used to escape verify() as RecursionError (traceback instead of a verdict).
    (export / "manifest.json").write_text("[" * 200000 + "]" * 200000)
    errs = verify_package.verify(export)
    assert errs and "not valid JSON" in errs[0]


@pytest.mark.skipif(os.name != "nt", reason="directory junctions are Windows-only")
def test_refuses_junctions(export, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "x.txt").write_text("secret")
    subprocess.run(["cmd", "/c", "mklink", "/J", str(export / "linked"), str(outside)], check=True, capture_output=True, stdin=subprocess.DEVNULL)
    try:
        with pytest.raises(PackageError, match="symlink"):
            build(export)
        assert verify_package.verify(export) != []
    finally:
        os.rmdir(export / "linked")  # removes the junction only, not its target


def test_source_file_is_a_bare_file_name(export):
    # S4-09: an absolute .blend path (user name, folders) must not ship inside the signed manifest.
    for p in ("C:\\Users\\someone\\cases\\molar.blend", "/home/someone/molar.blend"):
        (export / "export-info.json").write_text(json.dumps({"tool": "blender", "sourceFile": p}))
        assert build(export)["source"]["sourceFile"] == "molar.blend"


def test_blender_addon_records_only_the_blend_file_name():
    src = (PIPELINE / "blender" / "surgiflow_export.py").read_text(encoding="utf-8")
    assert '"sourceFile": os.path.basename(bpy.data.filepath)' in src
    assert '"sourceFile": bpy.data.filepath' not in src
    for banned in ("eval(", "exec(", "urllib", "socket", "requests"):
        assert banned not in src
