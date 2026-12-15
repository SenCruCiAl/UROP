"""Generate the Ed25519 manifest signing key pair.

    python -m scripts.gen_signing_key                      # dev defaults below
    python -m scripts.gen_signing_key <private.pem> <public.pem>

Dev defaults: private -> Code/backend/.secrets/manifest_signing_key.pem (gitignored; point SF_SIGNING_KEY_PATH at it),
public -> Code/app-core/config/package-signing-public.pem (bundled with the shell, safe to commit).
The private key is never printed.

The private key stays on the server (mounted as a secret); the public key is bundled into the
desktop shell, which verifies manifest.sig before using a package. Refuses to overwrite.
"""
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
DEFAULT_PRIVATE = BACKEND / ".secrets" / "manifest_signing_key.pem"
DEFAULT_PUBLIC = BACKEND.parent / "app-core" / "config" / "package-signing-public.pem"

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, PublicFormat


def main(priv_path: str, pub_path: str) -> int:
    priv, pub = Path(priv_path), Path(pub_path)
    if priv.exists() or pub.exists():
        print("refusing to overwrite an existing key", file=sys.stderr)
        return 1
    key = Ed25519PrivateKey.generate()
    priv.parent.mkdir(parents=True, exist_ok=True)
    priv.write_bytes(key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()))
    priv.chmod(0o600)
    pub.parent.mkdir(parents=True, exist_ok=True)
    pub.write_bytes(key.public_key().public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo))
    print(f"wrote {priv} and {pub}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 1:
        sys.exit(main(str(DEFAULT_PRIVATE), str(DEFAULT_PUBLIC)))
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1], sys.argv[2]))
