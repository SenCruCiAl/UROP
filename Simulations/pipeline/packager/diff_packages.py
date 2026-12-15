"""Report added / changed / removed files between two package versions (for incremental updates).

Usage: python diff_packages.py OLD NEW [--json]
OLD and NEW are package folders or manifest.json paths.
"Download" counts objects whose sha256 is not in OLD at all: that is what the desktop cache will fetch.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from common import load_manifest


def _load(p: Path) -> dict:
    p = Path(p)
    return load_manifest(p / "manifest.json" if p.is_dir() else p)


def diff(old: dict, new: dict) -> dict:
    a = {f["path"]: f for f in old["files"]}
    b = {f["path"]: f for f in new["files"]}
    old_hashes = {f["sha256"] for f in old["files"]}
    to_fetch = {f["sha256"]: f["size"] for f in new["files"] if f["sha256"] not in old_hashes}
    return {
        "from": f"{old['id']}@{old['version']}",
        "to": f"{new['id']}@{new['version']}",
        "added": sorted(p for p in b if p not in a),
        "removed": sorted(p for p in a if p not in b),
        "changed": sorted(p for p in b if p in a and (a[p]["sha256"], a[p]["size"]) != (b[p]["sha256"], b[p]["size"])),
        "unchanged": sum(1 for p in b if p in a and a[p]["sha256"] == b[p]["sha256"]),
        "downloadObjects": len(to_fetch),
        "downloadBytes": sum(to_fetch.values()),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("old", type=Path)
    ap.add_argument("new", type=Path)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    d = diff(_load(a.old), _load(a.new))
    if a.json:
        print(json.dumps(d, indent=2))
        return 0
    print(f"{d['from']} -> {d['to']}")
    for k, sign in (("added", "+"), ("changed", "~"), ("removed", "-")):
        for p in d[k]:
            print(f"  {sign} {p}")
    print(f"unchanged: {d['unchanged']}, to download: {d['downloadObjects']} object(s), {d['downloadBytes']} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
