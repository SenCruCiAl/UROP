"""Build manifest.json for a SurgiFlow package from an export folder.

Usage:
  python build_package.py EXPORT_DIR --id endo.molar-access --version 1.0.0 --title "Molar access" \
      --min-runtime 0.5.0 --entry scene.glb [--region "Mandible"] [--category "Endodontics"] \
      [--validation-status draft] [--reviewed-by NAME --review-date YYYY-MM-DD] [--notes TEXT] [--source-commit SHA]

Reads EXPORT_DIR/export-info.json (written by the Blender add-on) for source.tool/toolVersion/sourceFile when present.
Writes EXPORT_DIR/manifest.json. Signing (manifest.sig) is done by the backend, not here.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from common import (
    ID_RE, SEMVER_RE, VALIDATION_STATUSES, PackageError, check_manifest, kind_for, sha256_file,
    unsafe_path_reason, walk_files, RESERVED,
)


def build_manifest(export_dir: Path, meta: dict) -> dict:
    export_dir = Path(export_dir)
    if not export_dir.is_dir():
        raise PackageError(f"not a folder: {export_dir}")
    if export_dir.is_symlink():
        raise PackageError("export folder must not be a symlink")
    files = []
    for rel in walk_files(export_dir):
        if rel in RESERVED:
            continue
        why = unsafe_path_reason(rel)
        if why:
            raise PackageError(f"unsafe path {rel}: {why}")
        p = export_dir / rel
        files.append({"path": rel, "sha256": sha256_file(p), "size": p.stat().st_size, "kind": kind_for(rel)})
    files.sort(key=lambda f: f["path"])
    if not files:
        raise PackageError("export folder is empty")

    info = {}
    info_path = export_dir / "export-info.json"
    if info_path.is_file():
        info = json.loads(info_path.read_text(encoding="utf-8"))

    entry_path = meta["entry"]
    entry_kind = meta.get("entry_kind") or ("gltf" if entry_path.lower().endswith((".glb", ".gltf")) else "assetbundle")

    validation = {"status": meta.get("validation_status", "draft")}
    for src, dst in (("reviewed_by", "reviewedBy"), ("review_date", "date"), ("notes", "notes")):
        if meta.get(src):
            validation[dst] = meta[src]

    source = {"tool": info.get("tool", meta.get("source_tool", "unknown"))}
    for k_info, k_out in (("toolVersion", "toolVersion"), ("sourceFile", "sourceFile")):
        if info.get(k_info):
            source[k_out] = info[k_info]
    if "sourceFile" in source:  # file name only: an absolute path leaks the author's user name/folders into the signed manifest
        source["sourceFile"] = re.split(r"[\\/]", str(source["sourceFile"]))[-1]
    if meta.get("source_commit"):
        source["sourceCommit"] = meta["source_commit"]

    manifest = {
        "schema": 1,
        "id": meta["id"],
        "version": meta["version"],
        "title": meta["title"],
    }
    if meta.get("region"):
        manifest["anatomicalRegion"] = meta["region"]
    if meta.get("category"):
        manifest["procedureCategory"] = meta["category"]
    manifest.update({
        "minRuntime": meta["min_runtime"],
        "entry": {"kind": entry_kind, "path": entry_path},
        "files": files,
        "validation": validation,
        "source": source,
    })
    errs = check_manifest(manifest)
    if errs:
        raise PackageError("; ".join(errs))
    return manifest


def write_manifest(export_dir: Path, manifest: dict) -> Path:
    out = Path(export_dir) / "manifest.json"
    tmp = out.with_suffix(".json.tmp")
    tmp.write_bytes((json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    tmp.replace(out)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("export_dir", type=Path)
    ap.add_argument("--id", required=True)
    ap.add_argument("--version", required=True)
    ap.add_argument("--title", required=True)
    ap.add_argument("--min-runtime", required=True)
    ap.add_argument("--entry", required=True, help="path of the entry file inside the package, e.g. scene.glb")
    ap.add_argument("--entry-kind", choices=["gltf", "assetbundle"])
    ap.add_argument("--region")
    ap.add_argument("--category")
    ap.add_argument("--validation-status", default="draft", choices=VALIDATION_STATUSES)
    ap.add_argument("--reviewed-by")
    ap.add_argument("--review-date")
    ap.add_argument("--notes")
    ap.add_argument("--source-tool", default="unknown")
    ap.add_argument("--source-commit")
    a = ap.parse_args(argv)
    if not ID_RE.match(a.id) or not SEMVER_RE.match(a.version) or not SEMVER_RE.match(a.min_runtime):
        print("error: invalid --id, --version or --min-runtime", file=sys.stderr)
        return 2
    meta = {k: v for k, v in vars(a).items() if k != "export_dir"}
    try:
        manifest = build_manifest(a.export_dir, meta)
    except PackageError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    out = write_manifest(a.export_dir, manifest)
    print(f"wrote {out} ({len(manifest['files'])} files, validation: {manifest['validation']['status']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
