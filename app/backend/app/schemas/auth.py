import uuid

from pydantic import Field

from app.schemas import CamelModel


class LoginIn(CamelModel):
    email: str = Field(min_length=3, max_length=320)  # format checked by lookup, no email-validator dep
    password: str = Field(min_length=1, max_length=1024)


class RefreshIn(CamelModel):
    refresh_token: str = Field(min_length=1, max_length=200)


class TokenOut(CamelModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class OrganisationOut(CamelModel):
    id: uuid.UUID
    name: str


class MeOut(CamelModel):
    id: uuid.UUID
    email: str
    display_name: str
    roles: list[str]
    organisation: OrganisationOut
