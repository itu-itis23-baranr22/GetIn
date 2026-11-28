"""Kulüp şemaları (API sözleşmesi: ClubCreateRequest, Club; FR-14, FR-17)."""

import uuid
from typing import Literal

from pydantic import Field, field_validator

from app.schemas.common import CamelModel, IstanbulDateTime
from app.schemas.listing import UniversityRef


def _strip(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


class ClubCreate(CamelModel):
    name: str = Field(min_length=3, max_length=100)
    university_id: uuid.UUID
    description: str = Field(min_length=10, max_length=2000)

    _strip_text = field_validator("name", "description", mode="before")(_strip)


class ClubViewer(CamelModel):
    """Bakan kullanıcının kulüple ilişkisi; üyelik istekleri #40 ile gelecek."""

    role: Literal["admin", "member", "none"]
    membership_request_status: Literal["pending", "accepted", "rejected"] | None = None


class ClubOut(CamelModel):
    id: uuid.UUID
    name: str
    university: UniversityRef
    description: str
    logo_url: str | None
    member_count: int
    status: Literal["pending", "active", "rejected"]
    created_at: IstanbulDateTime
    viewer: ClubViewer
