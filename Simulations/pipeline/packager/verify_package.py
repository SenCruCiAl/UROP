"""Verify a package folder against its manifest.json.

Usage: python verify_package.py PACKAGE_DIR [--public-key key.pem]

Checks schema, path safety, symlinks, unlisted files, sha256 and size of every file.
With --public-key and a manifest.sig present, also checks the Ed25519 signature if the `cryptography`
package is installed; otherwise it says plainly that the signature was NOT checked.
Exit code 0 = valid, 1 = invalid.
"""
from __future__ import annotations

import argparse
import base64
import sys
from pathlib import Path

from common import PackageError, RESERVED, check_manifest, load_manifest, sha256_file, walk_files


def verify(pkg_dir: Path) -> list[str]:
    pkg_dir = Path(pkg_dir)
    mpath = pkg_dir / "manifest.json"
    if not mpath.is_file():
        return ["manifest.json missing"]
    try:
        m = load_manifest(mpath)
    except (ValueError, RecursionError) as e:  # hostile nesting must give a verdict, not a traceback
        return [f"manifest.json is not valid JSON: {e}"]
    errs = check_manifest(m)
    if errs:
        return errs
    try:
        present = walk_files(pkg_dir)
    except PackageError as e:
        return [str(e)]
    listed = {f["path"]: f for f in m["files"]}
    for rel in present:
        if rel not in listed and rel not in RESERVED:
            errs.append(f"unlisted file: {rel}")
    for path, f in listed.items():
        p = pkg_dir / path
        if not p.is_file():
            errs.append(f"missing file: {path}")
        elif p.stat().st_size != f["size"]:
            errs.append(f"size mismatch: {path}")
        elif sha256_file(p) != f["sha256"]:
            errs.append(f"hash mismatch: {path}")
    return errs


def check_signature(pkg_dir: Path, public_key_pem: bytes) -> tuple[bool | None, str]:
    """(True, msg) valid, (False, msg) invalid, (None, msg) not checked."""
    sig_path = Path(pkg_dir) / "manifest.sig"
    if not sig_path.is_file():
        return False, "manifest.sig missing"
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        from cryptography.hazmat.primitives.serialization import load_pem_public_key
    except ImportError:
        return None, "signature NOT checked: the 'cryptography' package is not installed"
    try:
        key = load_pem_public_key(public_key_pem)
    except ValueError:
        return False, "public key is not readable PEM"
    if not isinstance(key, Ed25519PublicKey):
        return False, "public key is not Ed25519"
    try:
        key.verify(base64.b64decode(sig_path.read_text().strip(), validate=True), (Path(pkg_dir) / "manifest.json").read_bytes())
    except (InvalidSignature, ValueError):
        return False, "signature INVALID"
    return True, "signature valid"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("package_dir", type=Path)
    ap.add_argument("--public-key", type=Path, help="Ed25519 public key (PEM) to check manifest.sig")
    a = ap.parse_args(argv)
    errs = verify(a.package_dir)
    for e in errs:
        print(f"FAIL {e}")
    ok = not errs
    if a.public_key:
        sig_ok, msg = check_signature(a.package_dir, a.public_key.read_bytes())
        print(("OK   " if sig_ok else "FAIL " if sig_ok is False else "WARN ") + msg)
        ok = ok and sig_ok is not False
    else:
        print("WARN signature not checked (no --public-key given)")
    print("package VALID" if ok else "package INVALID")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
