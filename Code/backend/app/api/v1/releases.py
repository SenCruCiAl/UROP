"""Desktop app update check. Public (no auth): returns only release metadata from settings, no secrets."""
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.core.deps import SettingsDep
from app.schemas.releases import AppLatestOut

router = APIRouter(tags=["app"])


@router.get("/app/latest", response_model=AppLatestOut)
def app_latest(
    settings: SettingsDep,
    platform: Annotated[str, Query(pattern=r"^[a-z0-9_-]{1,32}$")],
    channel: Annotated[str, Query(pattern=r"^[a-z0-9_-]{1,32}$")] = "stable",
):
    release = settings.app_releases.get(f"{platform}/{channel}")
    if release is None:
        raise HTTPException(404, "no release for this platform and channel")
    return release
