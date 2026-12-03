"""Pure-stdlib tests: run with `python -m pytest tests/test_manifest_rules.py` (no deps needed)."""
import copy
import hashlib
import io
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import manifest_rules as mr  # noqa: E402
from app.core.http_range import RangeNotSatisfiable, parse_range  # noqa: E402
from app.services.session_rules import TransitionError, end_transition, status_after_events  # noqa: E402

GLB = b"glTF fake model bytes"


def _manifest(**over):
    m = {
        "schema": 1,
        "id": "endo.molar-rct",
        "version": "1.2.0",
        "title": "Molar access",
        "minRuntime": "0.1.0",
        "entry": {"kind": "gltf", "path": "models/tooth.glb"},
        "files": [
            {"path": "models/tooth.glb", "sha256": hashlib.sha256(GLB).hexdigest(), "size": len(GLB), "kind": "model"}
        ],
        "validation": {"status": "draft"},
        "source": {"tool": "blender", "toolVersion": "4.2"},
    }
    m.update(over)
    return m


def test_valid_manifest():
    assert mr.validate_manifest(_manifest()) == []


@pytest.mark.parametrize(
    "path",
    ["../x", "a/../b", "/etc/passwd", "C:/x", "c:x", "a\\b", "a//b", "./a", "a/", "", "a/b:stream", "a\x00b", None],
)
def test_unsafe_paths(path):
    assert mr.check_path(path) is not None


@pytest.mark.parametrize("path", ["a", "models/tooth.glb", "a.b/c-d_e.png", "..a/b..", "x/.hidden"])
def test_safe_paths(path):
    assert mr.check_path(path) is None


@pytest.mark.parametrize(
    "change",
    [
        {"schema": 2},
        {"schema": True},
        {"id": "Bad_ID"},
        {"version": "1.2"},
        {"title": ""},
        {"extra": 1},
        {"entry": {"kind": "fbx", "path": "models/tooth.glb"}},
        {"entry": {"kind": "gltf", "path": "missing.glb"}},
        {"validation": {"status": "validated"}},
        {"validation": {"status": "clinician-reviewed"}},
        {"source": {}},
    ],
)
def test_invalid_fields(change):
    assert mr.validate_manifest(_manifest(**change))


def test_missing_key():
    m = _manifest()
    del m["files"]
    assert any("missing" in e for e in mr.validate_manifest(m))


def test_clinician_reviewed_with_reviewer_and_date_ok():
    m = _manifest(validation={"status": "clinician-reviewed", "reviewedBy": "Dr A", "date": "2026-01-02"})
    assert mr.validate_manifest(m) == []


@pytest.mark.parametrize(
    "file_change",
    [
        {"sha256": "ABC"},
        {"size": -1},
        {"size": 1.5},
        {"size": True},
        {"kind": "video"},
        {"path": "../escape.glb"},
        {"path": "manifest.json"},
        {"extra": 1},
    ],
)
def test_invalid_file_entries(file_change):
    m = _manifest()
    m["files"].append({**copy.deepcopy(m["files"][0]), "path": "other.bin", **file_change})
    assert mr.validate_manifest(m)


def test_duplicate_paths_case_insensitive():
    m = _manifest()
    m["files"].append({**m["files"][0], "path": "MODELS/tooth.glb"})
    assert any("duplicate" in e for e in mr.validate_manifest(m))


def test_parse_manifest():
    m, errs = mr.parse_manifest(json.dumps(_manifest()).encode())
    assert errs == [] and m["id"] == "endo.molar-rct"
    m, errs = mr.parse_manifest(b"\xff not json")
    assert m is None and errs


def test_hash_stream_limit_and_sink():
    sink = io.BytesIO()
    sha, size = mr.hash_stream(io.BytesIO(GLB), sink=sink)
    assert sha == hashlib.sha256(GLB).hexdigest() and size == len(GLB) and sink.getvalue() == GLB
    big = io.BytesIO(b"x" * (3 * mr.CHUNK))
    _, size = mr.hash_stream(big, limit=10)
    assert size > 10 and size <= mr.CHUNK  # stopped after the first chunk


def _write_pkg(root: Path, manifest: dict, files: dict[str, bytes]):
    (root / "manifest.json").write_text(json.dumps(manifest))
    for rel, data in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)


def test_verify_tree_ok(tmp_path):
    _write_pkg(tmp_path, _manifest(), {"models/tooth.glb": GLB})
    (tmp_path / "manifest.sig").write_text("sig")
    assert mr.verify_tree(tmp_path, _manifest()) == []


def test_verify_tree_mismatch_missing_extra(tmp_path):
    _write_pkg(tmp_path, _manifest(), {"models/tooth.glb": GLB + b"!", "stray.txt": b"x"})
    errs = mr.verify_tree(tmp_path, _manifest())
    assert any("size" in e for e in errs) and any("not listed" in e for e in errs)
    (tmp_path / "models/tooth.glb").unlink()
    assert any("missing" in e for e in mr.verify_tree(tmp_path, _manifest()))


def test_verify_tree_hash_mismatch_same_size(tmp_path):
    _write_pkg(tmp_path, _manifest(), {"models/tooth.glb": b"X" * len(GLB)})
    assert any("sha256" in e for e in mr.verify_tree(tmp_path, _manifest()))


def test_check_file():
    f = _manifest()["files"][0]
    assert mr.check_file(f, f["sha256"], f["size"]) is None
    assert mr.check_file(f, f["sha256"], f["size"] + 1)
    assert mr.check_file(f, "0" * 64, f["size"])


# --- HTTP Range (object downloads) ---------------------------------------------------------

@pytest.mark.parametrize(
    "header,expected",
    [
        (None, None),
        ("bytes=0-9", (0, 9)),
        ("bytes=10-", (10, 99)),
        ("bytes=-5", (95, 99)),
        ("bytes=-500", (0, 99)),
        ("bytes=90-500", (90, 99)),
        ("bytes=5-1", None),
        ("bytes=0-1,5-6", None),
        ("items=0-1", None),
        ("bytes=-", None),
    ],
)
def test_parse_range(header, expected):
    assert parse_range(header, 100) == expected


@pytest.mark.parametrize("header,size", [("bytes=100-", 100), ("bytes=-0", 100), ("bytes=-1", 0)])
def test_range_not_satisfiable(header, size):
    with pytest.raises(RangeNotSatisfiable):
        parse_range(header, size)


# --- session status rules ------------------------------------------------------------------

def test_session_flow():
    assert status_after_events("created") == "in_progress"
    assert status_after_events("in_progress") == "in_progress"
    assert status_after_events("interrupted") == "interrupted"
    assert end_transition("in_progress", "completed") == "completed"
    assert end_transition("completed", "completed") is None  # idempotent
    assert end_transition("interrupted", "aborted") == "aborted"


@pytest.mark.parametrize(
    "current,requested",
    [("interrupted", "completed"), ("completed", "aborted"), ("aborted", "completed"), ("in_progress", "created")],
)
def test_session_forbidden(current, requested):
    with pytest.raises(TransitionError):
        end_transition(current, requested)


@pytest.mark.parametrize("current", ["completed", "aborted"])
def test_no_events_after_terminal(current):
    with pytest.raises(TransitionError):
        status_after_events(current)
