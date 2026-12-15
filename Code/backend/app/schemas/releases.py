from pydantic import Field

from app.schemas import CamelModel

_SEMVER = r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$"


class AppLatestOut(CamelModel):
    version: str = Field(pattern=_SEMVER)
    min_supported: str = Field(pattern=_SEMVER)
    notes_url: str = ""
