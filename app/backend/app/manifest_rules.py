"""Package manifest rules (contracts/README.md section 2, package-manifest.schema.json).

Pure standard library on purpose: the pipeline packager/verifier imports the same file.
Every check returns a list of human-readable errors; an empty list means valid.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, BinaryIO

MANIFEST_NAME = "manifest.json"
SIGNATURE_NAME = "manifest.sig"
RESERVED_NAMES = {MANIFEST_NAME, SIGNATURE_NAME}

_ID_RE = re.compile(r"^[a-z0-9]+(?:[.-][a-z0-9]+)*$")
_SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DRIVE_RE = re.compile(r"^[A-Za-z]:")

FILE_KINDS = {"model", "texture", "environment", "animation", "config", "assetbundle", "other"}
ENTRY_KINDS = {"gltf", "assetbundle"}
VALIDATION_STATUSES = {"draft", "internal-review", "clinician-reviewed"}
TOP_KEYS_REQUIRED = {"schema", "id", "version", "title", "minRuntime", "entry", "files", "validation", "source"}
TOP_KEYS_ALLOWED = TOP_KEYS_REQUIRED | {"anatomicalRegion", "procedureCategory"}
FILE_KEYS = {"path", "sha256", "size", "kind"}

CHUNK = 1024 * 1024


def check_path(path: Any) -> str | None:
    """Return why `path` is unsafe as a package-relative path, or None if it is safe."""
    if not isinstance(path, str) or not path:
        return "path must be a non-empty string"
    if "\\" in path:
        return f"{path!r}: backslash not allowed"
    if path.startswith("/"):
        return f"{path!r}: absolute path not allowed"
    if _DRIVE_RE.match(path) or ":" in path:
        return f"{path!r}: drive letter or ':' not allowed"
    if any(ord(c) < 32 or ord(c) == 127 for c in path):
        return f"{path!r}: control characters not allowed"
    for seg in path.split("/"):
        if seg in ("", ".", ".."):
            return f"{path!r}: empty, '.' or '..' segment not allowed"
    return None


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def validate_manifest(m: Any) -> list[str]:
    """Structural validation equivalent to package-manifest.schema.json plus the README rules."""
    if not isinstance(m, dict):
        return ["manifest must be a JSON object"]
    errors: list[str] = []
    missing = TOP_KEYS_REQUIRED - m.keys()
    if missing:
        errors.append(f"missing keys: {sorted(missing)}")
    extra = m.keys() - TOP_KEYS_ALLOWED
    if extra:
        errors.append(f"unknown keys: {sorted(extra)}")

    if "schema" in m and (not _is_int(m["schema"]) or m["schema"] != 1):
        errors.append("schema must be 1")
    if "id" in m and not (isinstance(m["id"], str) and _ID_RE.match(m["id"])):
        errors.append("id must match ^[a-z0-9]+(?:[.-][a-z0-9]+)*$")
    for key in ("version", "minRuntime"):
        if key in m and not (isinstance(m[key], str) and _SEMVER_RE.match(m[key])):
            errors.append(f"{key} must be MAJOR.MINOR.PATCH")
    if "title" in m and not (isinstance(m["title"], str) and m["title"]):
        errors.append("title must be a non-empty string")
    for key in ("anatomicalRegion", "procedureCategory"):
        if key in m and not isinstance(m[key], str):
            errors.append(f"{key} must be a string")

    paths: set[str] = set()
    files = m.get("files")
    if "files" in m:
        if not isinstance(files, list):
            errors.append("files must be an array")
        else:
            folded: set[str] = set()
            for i, f in enumerate(files):
                if not isinstance(f, dict):
                    errors.append(f"files[{i}] must be an object")
                    continue
                if f.keys() != FILE_KEYS:
                    errors.append(f"files[{i}] must have exactly keys {sorted(FILE_KEYS)}")
                p = f.get("path")
                err = check_path(p)
                if err:
                    errors.append(f"files[{i}]: {err}")
                elif p in RESERVED_NAMES:
                    errors.append(f"files[{i}]: {p} must not be listed")
                elif p.casefold() in folded:
                    # case-insensitive duplicates collide on Windows/macOS file systems
                    errors.append(f"files[{i}]: duplicate path {p!r}")
                else:
                    folded.add(p.casefold())
                    paths.add(p)
                if not (isinstance(f.get("sha256"), str) and _SHA256_RE.match(f["sha256"])):
                    errors.append(f"files[{i}]: sha256 must be 64 lowercase hex chars")
                if not (_is_int(f.get("size")) and f["size"] >= 0):
                    errors.append(f"files[{i}]: size must be an integer >= 0")
                if f.get("kind") not in FILE_KINDS:
                    errors.append(f"files[{i}]: kind must be one of {sorted(FILE_KINDS)}")

    entry = m.get("entry")
    if "entry" in m:
        if not isinstance(entry, dict) or not {"kind", "path"} <= entry.keys():
            errors.append("entry must be an object with kind and path")
        else:
            if entry["kind"] not in ENTRY_KINDS:
                errors.append(f"entry.kind must be one of {sorted(ENTRY_KINDS)}")
            err = check_path(entry["path"])
            if err:
                errors.append(f"entry: {err}")
            elif isinstance(files, list) and entry["path"] not in paths:
                errors.append("entry.path must be one of the listed files")

    val = m.get("validation")
    if "validation" in m:
        if not isinstance(val, dict) or "status" not in val:
            errors.append("validation must be an object with status")
        else:
            if val["status"] not in VALIDATION_STATUSES:
                errors.append(f"validation.status must be one of {sorted(VALIDATION_STATUSES)}")
            for key in ("reviewedBy", "notes"):
                if key in val and not isinstance(val[key], str):
                    errors.append(f"validation.{key} must be a string")
            if "date" in val and not (isinstance(val["date"], str) and _DATE_RE.match(val["date"])):
                errors.append("validation.date must be YYYY-MM-DD")
            if val["status"] == "clinician-reviewed" and not (val.get("reviewedBy") and val.get("date")):
                errors.append("clinician-reviewed requires reviewedBy and date")

    src = m.get("source")
    if "source" in m:
        if not isinstance(src, dict) or not isinstance(src.get("tool"), str):
            errors.append("source must be an object with a string tool")
        else:
            for key in ("toolVersion", "sourceFile", "sourceCommit"):
                if key in src and not isinstance(src[key], str):
                    errors.append(f"source.{key} must be a string")
    return errors


def parse_manifest(raw: bytes) -> tuple[dict | None, list[str]]:
    """Parse manifest bytes (UTF-8 JSON) and validate. Returns (manifest or None, errors)."""
    try:
        m = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        return None, [f"manifest is not valid UTF-8 JSON: {e}"]
    errors = validate_manifest(m)
    return (None, errors) if errors else (m, [])


def hash_stream(stream: BinaryIO, limit: int | None = None, sink: BinaryIO | None = None) -> tuple[str, int]:
    """sha256 + size of a stream. Stops reading once more than `limit` bytes were seen
    (returned size is then limit+something, so the caller's size check fails) - zip-bomb guard."""
    h = hashlib.sha256()
    size = 0
    while chunk := stream.read(CHUNK):
        h.update(chunk)
        size += len(chunk)
        if sink is not None:
            sink.write(chunk)
        if limit is not None and size > limit:
            break
    return h.hexdigest(), size


def check_file(listed: dict, sha256: str, size: int) -> str | None:
    if size != listed["size"]:
        return f"{listed['path']}: size {size} != manifest {listed['size']}"
    if sha256 != listed["sha256"]:
        return f"{listed['path']}: sha256 mismatch"
    return None


def verify_tree(root: Path | str, manifest: dict) -> list[str]:
    """Loader rule for an unpacked package folder: every listed file present with matching
    size/hash, nothing unlisted, nothing escaping the folder (incl. symlinks)."""
    root = Path(root).resolve()
    errors = validate_manifest(manifest)
    if errors:
        return errors
    listed = {f["path"]: f for f in manifest["files"]}
    present: set[str] = set()
    for p in root.rglob("*"):
        rel = p.relative_to(root).as_posix()
        if p.is_symlink():
            errors.append(f"{rel}: symlinks not allowed")
            continue
        if p.is_dir():
            continue
        if rel in RESERVED_NAMES:
            continue
        if rel not in listed:
            errors.append(f"{rel}: file not listed in manifest")
            continue
        present.add(rel)
    for rel, f in listed.items():
        if rel not in present:
            if not any(e.startswith(f"{rel}:") for e in errors):
                errors.append(f"{rel}: listed file missing")
            continue
        target = (root / rel).resolve()
        if not target.is_relative_to(root):
            errors.append(f"{rel}: escapes package folder")
            continue
        with target.open("rb") as fh:
            sha, size = hash_stream(fh, limit=f["size"])
        err = check_file(f, sha, size)
        if err:
            errors.append(err)
    return errors
