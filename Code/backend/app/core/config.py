import re
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.schemas.releases import AppLatestOut


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="SF_", extra="ignore")

    environment: str = "dev"
    database_url: str = "postgresql+psycopg://surgiflow@localhost:5432/surgiflow"
    # Empty = single small server without Redis or a worker (free hosting): login limits are kept in memory, package
    # upload is off, and packages are published straight to the database with scripts.publish_cloud.
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: SecretStr
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"  # pinned: never "none" or an asymmetric alg
    jwt_issuer: str = "surgiflow-api"
    jwt_audience: str = "surgiflow"
    access_token_ttl_s: int = 15 * 60
    refresh_token_ttl_s: int = 14 * 24 * 3600

    # Ed25519 private key (PEM, unencrypted) used to sign manifests; mount as a secret file.
    signing_key_path: Path = Path("/run/secrets/manifest_signing_key")
    object_store_dir: Path = Path("/data/objects")
    staging_dir: Path = Path("/data/staging")
    max_package_bytes: int = 4 * 1024**3  # upload size AND total unpacked size (zip-bomb cap)
    max_json_body_bytes: int = 4 * 1024**2  # every request body except the package upload

    login_max_attempts: int = 5
    login_window_s: int = 300
    login_max_attempts_per_account: int = 0  # all IPs combined; 0 = 3 x login_max_attempts

    cors_origins: list[str] = []

    # GET /app/latest, keyed "<platform>/<channel>" (platform = Node's `${process.platform}-${process.arch}`).
    # Env: SF_APP_RELEASES='{"win32-x64/stable": {"version": "0.2.0", "minSupported": "0.1.0", "notesUrl": "https://..."}}'
    app_releases: dict[str, AppLatestOut] = {
        "win32-x64/stable": AppLatestOut(version="0.1.0", min_supported="0.1.0"),
    }

    @field_validator("database_url")
    @classmethod
    def _psycopg_url(cls, v: str) -> str:
        # Hosts hand out postgres:// or postgresql://; SQLAlchemy needs the psycopg driver named in the scheme.
        return re.sub(r"^postgres(ql)?://", "postgresql+psycopg://", v.strip())

    @field_validator("jwt_secret")
    @classmethod
    def _long_secret(cls, v: SecretStr) -> SecretStr:
        if len(v.get_secret_value()) < 32 or v.get_secret_value().startswith("CHANGE_ME"):
            raise ValueError("SF_JWT_SECRET must be a random value of at least 32 characters")
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
