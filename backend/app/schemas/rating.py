"""Yoklama, puanlama ve no-show itirazı şemaları (API sözleşmesi: Attendance, AttendanceUpdate,
RatingTasks, RatingCreate, Rating, DisputeCreate, Dispute, AcceptRejectDecision; #49)."""

import uuid
from typing import Literal

from pydantic import Field, field_validator

from app.schemas.common import CamelModel, IstanbulDateTime
from app.schemas.listing import UserSummary


def _strip(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


class AttendanceEntryOut(CamelModel):
    user: UserSummary
    status: Literal["attended", "no_show", "unmarked"]


class AttendanceOut(CamelModel):
    # Yoklamanın kesinleştiği an: bitişten 24 saat sonra (FR-33.2, FR-33.3).
    window_closes_at: IstanbulDateTime
    finalized: bool
    entries: list[AttendanceEntryOut]


class AttendanceMark(CamelModel):
    user_id: uuid.UUID
    status: Literal["attended", "no_show"]


class AttendanceUpdate(CamelModel):
    entries: list[AttendanceMark] = Field(min_length=1, max_length=100)


class RatingTaskOut(CamelModel):
    user: UserSummary
    rated_by_me: bool


class RatingTasksOut(CamelModel):
    window_open: bool
    window_closes_at: IstanbulDateTime | None
    attendees: list[RatingTaskOut]


class RatingCreate(CamelModel):
    ratee_id: uuid.UUID
    stars: int = Field(ge=1, le=5)


class RatingOut(CamelModel):
    """Yalnızca puanı verene döner (FR-35.1)."""

    id: uuid.UUID
    ratee_id: uuid.UUID
    stars: int
    created_at: IstanbulDateTime


class DisputeCreate(CamelModel):
    explanation: str = Field(min_length=10, max_length=500)

    _strip_explanation = field_validator("explanation", mode="before")(_strip)


class DisputeOut(CamelModel):
    id: uuid.UUID
    listing_id: uuid.UUID
    status: Literal["pending", "accepted", "rejected"]
    created_at: IstanbulDateTime


class DisputeDecision(CamelModel):
    """API sözleşmesi: AcceptRejectDecision."""

    decision: Literal["accept", "reject"]
    reason: str | None = Field(default=None, max_length=500)

    @field_validator("reason", mode="before")
    @classmethod
    def blank_is_none(cls, value: object) -> object:
        value = _strip(value)
        return value or None
