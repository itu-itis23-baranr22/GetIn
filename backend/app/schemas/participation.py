"""Katılım isteği şemaları (API sözleşmesi: JoinRequest, JoinRequestPage, WithdrawResponse,
Participant; FR-22 – FR-26)."""

import uuid

from pydantic import Field, field_validator

from app.models.listing import ListingStatus
from app.models.participation import JoinRequestStatus
from app.schemas.common import CamelModel, IstanbulDateTime
from app.schemas.listing import UserSummary

MESSAGE_MAX = 300


class JoinRequestCreate(CamelModel):
    message: str | None = Field(default=None, max_length=MESSAGE_MAX)

    @field_validator("message", mode="before")
    @classmethod
    def strip_message(cls, value: object) -> object:
        return value.strip() or None if isinstance(value, str) else value


class ReasonRequest(CamelModel):
    reason: str | None = Field(default=None, max_length=300)

    @field_validator("reason", mode="before")
    @classmethod
    def strip_reason(cls, value: object) -> object:
        return value.strip() or None if isinstance(value, str) else value


class ListingRef(CamelModel):
    id: uuid.UUID
    title: str
    start_time: IstanbulDateTime
    status: ListingStatus


class WaitlistOffer(CamelModel):
    offered_at: IstanbulDateTime
    expires_at: IstanbulDateTime


class JoinRequestOut(CamelModel):
    id: uuid.UUID
    listing: ListingRef
    applicant: UserSummary
    message: str | None
    status: JoinRequestStatus
    waitlist_position: int | None
    offer: WaitlistOffer | None
    promoted_from_waitlist: bool
    # Yalnızca tekrarlanan işaretli mesajlar nedeniyle otomatik çıkarılmada dolu.
    removal_reason: str | None = None
    created_at: IstanbulDateTime
    updated_at: IstanbulDateTime


class JoinRequestPage(CamelModel):
    page: int
    page_size: int
    total_items: int
    items: list[JoinRequestOut]


class WithdrawResponse(CamelModel):
    join_request: JoinRequestOut
    last_minute_cancellation: bool


class Participant(CamelModel):
    user: UserSummary
    join_request_id: uuid.UUID
    approved_at: IstanbulDateTime
    promoted_from_waitlist: bool


class ParticipantList(CamelModel):
    organizer: UserSummary
    items: list[Participant]
