"""Dev seed: one organisation + users. Passwords come ONLY from env vars, never from code.

    SF_SEED_ORG=Demo Dental School
    SF_SEED_ADMIN_EMAIL=...       SF_SEED_ADMIN_PASSWORD=...        (org_admin + content_manager)
    SF_SEED_CONTENT_EMAIL=...     SF_SEED_CONTENT_PASSWORD=...      (optional, content_manager only)
    SF_SEED_INSTRUCTOR_EMAIL=...  SF_SEED_INSTRUCTOR_PASSWORD=...   (optional)
    SF_SEED_TRAINEE_EMAIL=...     SF_SEED_TRAINEE_PASSWORD=...      (optional)

Run: python -m scripts.seed_dev   (idempotent: existing users are left untouched)
"""
import os
import sys

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.models import Organisation, User
from app.db.session import get_sessionmaker

ACCOUNTS = {
    "ADMIN": ["org_admin", "content_manager"],
    "CONTENT": ["content_manager"],
    "INSTRUCTOR": ["instructor"],
    "TRAINEE": ["trainee"],
}


def main() -> int:
    if get_settings().environment != "dev":
        print("refusing to seed: SF_ENVIRONMENT is not 'dev'", file=sys.stderr)
        return 1
    org_name = os.environ.get("SF_SEED_ORG", "Demo Organisation")
    with get_sessionmaker()() as db:
        org = db.query(Organisation).filter_by(name=org_name).one_or_none()
        if org is None:
            org = Organisation(name=org_name)
            db.add(org)
            db.flush()
        for key, roles in ACCOUNTS.items():
            email = os.environ.get(f"SF_SEED_{key}_EMAIL", "").strip().lower()
            password = os.environ.get(f"SF_SEED_{key}_PASSWORD", "")
            if not email:
                if key == "ADMIN":
                    print("SF_SEED_ADMIN_EMAIL is required", file=sys.stderr)
                    return 1
                continue
            if len(password) < 12:
                print(f"SF_SEED_{key}_PASSWORD must be set and at least 12 characters", file=sys.stderr)
                return 1
            if db.query(User).filter_by(email=email).one_or_none():
                print(f"exists: {email}")
                continue
            db.add(User(org_id=org.id, email=email, display_name=key.title(), roles=roles,
                        password_hash=hash_password(password)))
            print(f"created: {email} {roles}")
        db.commit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
