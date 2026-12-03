"""Shared rules for building and verifying SurgiFlow packages (contracts/README.md section 2). Stdlib only."""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

ID_RE = re.compile(r"^[a-z0-9]+(?:[.-][a-z0-9]+)*$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
VALIDATION_STATUSES = ("draft", "internal-review", "clinician-reviewed")
KINDS = ("model", "texture", "environment", "animation", "config", "assetbundle", "other")
RESERVED = {"manifest.json", "manifest.sig"}
_WIN_RESERVED = re.compile(r"^(con|prn|aux|nul|com[1-9]|lpt[1-9])(\..*)?$", re.IGNORECASE)

KIND_BY_EXT = {
    ".glb": "model", ".gltf": "model", ".bin": "model",
    ".png": "texture", ".jpg": "texture", ".jpeg": "texture", ".ktx2": "texture", ".webp": "texture", ".tga": "texture",
    ".hdr": "environment", ".exr": "environment",
    ".anim": "animation",
    ".json": "config", ".yaml": "config", ".yml": "config", ".txt": "config",
    ".bundle": "assetbundle", ".assetbundle": "assetbundle", ".unity3d": "assetbundle",
}


class PackageError(Exception):
    pass


def kind_for(path: str) -> str:
    return KIND_BY_EXT.get(os.path.splitext(path)[1].lower(), "other")


def unsafe_path_reason(p: str) -> str | None:
    """Same rules as desktop/src/package-cache.mjs unsafePathReason. None means safe."""
    if not isinstance(p, str) or not p:
        return "empty path"
    if "\\" in p:
        return "backslash in path"
    if re.search(r"[\x00-\x1f]", p):
        return "control character in path"
    if p.startswith("/"):
        return "absolute path"
    if re.match(r"^[A-Za-z]:", p):
        return "drive letter"
    for seg in p.split("/"):
        if seg in ("", ".", ".."):
            return f'bad segment "{seg}"'
        if _WIN_RESERVED.match(seg) or re.search(r'[<>:"|?*]', seg) or seg[-1] in ". ":
            return f'segment not portable "{seg}"'
    return None


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def walk_files(root: Path) -> list[str]:
    """Relative forward-slash paths of every regular file. Raises on symlinks/junctions (never followed)."""
    out = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        for name in dirnames + filenames:
            full = Path(dirpath, name)
            if full.is_symlink() or (hasattr(full, "is_junction") and full.is_junction()):
                raise PackageError(f"symlink not allowed: {full.relative_to(root).as_posix()}")
        for name in filenames:
            out.append(Path(dirpath, name).relative_to(root).as_posix())
    return sorted(out)


def check_manifest(m: dict) -> list[str]:
    """Schema checks (package-manifest.schema.json) without a jsonschema dependency. Returns errors."""
    errs: list[str] = []
    if not isinstance(m, dict):
        return ["manifest is not an object"]
    allowed = {"schema", "id", "version", "title", "anatomicalRegion", "procedureCategory", "minRuntime",
               "entry", "files", "validation", "source"}
    for k in m:
        if k not in allowed:
            errs.append(f"unknown top-level field {k}")
    for k in ("schema", "id", "version", "title", "minRuntime", "entry", "files", "validation", "source"):
        if k not in m:
            errs.append(f"missing {k}")
    if errs:
        return errs
    if m["schema"] != 1:
        errs.append("schema must be 1")
    if not isinstance(m["id"], str) or not ID_RE.match(m["id"]):
        errs.append("invalid id")
    for k in ("version", "minRuntime"):
        if not isinstance(m[k], str) or not SEMVER_RE.match(m[k]):
            errs.append(f"invalid {k}")
    if not isinstance(m["title"], str) or not m["title"]:
        errs.append("invalid title")
    e = m["entry"]
    if not isinstance(e, dict) or e.get("kind") not in ("gltf", "assetbundle") or not isinstance(e.get("path"), str):
        errs.append("invalid entry")
    v = m["validation"]
    if not isinstance(v, dict) or v.get("status") not in VALIDATION_STATUSES:
        errs.append("invalid validation.status")
    elif v["status"] == "clinician-reviewed" and not (v.get("reviewedBy") and DATE_RE.match(str(v.get("date", "")))):
        errs.append("clinician-reviewed requires validation.reviewedBy and validation.date")
    if not isinstance(m["source"], dict) or not isinstance(m["source"].get("tool"), str):
        errs.append("invalid source.tool")
    files = m["files"]
    if not isinstance(files, list):
        return errs + ["files must be an array"]
    seen = set()
    for f in files:
        if not isinstance(f, dict) or set(f) != {"path", "sha256", "size", "kind"}:
            errs.append(f"file entry must have exactly path, sha256, size, kind: {f!r}")
            continue
        why = unsafe_path_reason(f["path"])
        if why:
            errs.append(f"{f['path']}: {why}")
            continue
        if f["path"].lower() in RESERVED:  # Windows: MANIFEST.JSON is manifest.json
            errs.append(f"{f['path']}: reserved name")
        if f["path"].lower() in seen:
            errs.append(f"duplicate path {f['path']}")
        seen.add(f["path"].lower())
        if not isinstance(f["sha256"], str) or not SHA_RE.match(f["sha256"]):
            errs.append(f"{f['path']}: invalid sha256")
        if not isinstance(f["size"], int) or isinstance(f["size"], bool) or f["size"] < 0:
            errs.append(f"{f['path']}: invalid size")
        if f["kind"] not in KINDS:
            errs.append(f"{f['path']}: invalid kind")
    if isinstance(e, dict) and not any(isinstance(f, dict) and f.get("path") == e.get("path") for f in files):
        errs.append("entry.path is not a listed file")
    return errs


def load_manifest(path: Path) -> dict:
    with open(path, "rb") as f:
        return json.loads(f.read().decode("utf-8"))
