"""Kulüp şemaları (API sözleşmesi: ClubCreateRequest, Club, ClubPage, ClubMember,
MembershipRequest; FR-14, FR-15, FR-17)."""

import uuid
from typing import Literal

from pydantic import Field, field_validator

from app.schemas.common import CamelModel, IstanbulDateTime
from app.schemas.listing import UniversityRef, UserSummary


def _strip(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


class ClubCreate(CamelModel):
    name: str = Field(min_length=3, max_length=100)
    university_id: uuid.UUID
    description: str = Field(min_length=10, max_length=2000)

    _strip_text = field_validator("name", "description", mode="before")(_strip)


class ClubViewer(CamelModel):
    """Bakan kullanıcının kulüple ilişkisi ve son üyelik isteğinin durumu."""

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


class ClubPage(CamelModel):
    page: int
    page_size: int
    total_items: int
    items: list[ClubOut]


class ClubMemberOut(CamelModel):
    user: UserSummary
    role: Literal["admin", "member"]
    joined_at: IstanbulDateTime


class ClubMemberPage(CamelModel):
    page: int
    page_size: int
    total_items: int
    items: list[ClubMemberOut]


class ClubMemberUpdate(CamelModel):
    role: Literal["admin", "member"]


class MembershipRequestCreate(CamelModel):
    message: str | None = Field(default=None, max_length=300)

    _strip_text = field_validator("message", mode="before")(_strip)

    @field_validator("message")
    @classmethod
    def empty_message_is_none(cls, value: str | None) -> str | None:
        return value or None


class MembershipRequestOut(CamelModel):
    id: uuid.UUID
    club_id: uuid.UUID
    user: UserSummary
    message: str | None
    status: Literal["pending", "accepted", "rejected"]
    created_at: IstanbulDateTime
    decided_at: IstanbulDateTime | None


class MembershipRequestPage(CamelModel):
    page: int
    page_size: int
    total_items: int
    items: list[MembershipRequestOut]
