"""Yoklama, puanlama ve no-show itirazı (WBS-11.1, #49; US-24, US-39, US-45; FR-33, FR-34,
FR-35, FR-57). İş kuralları ve zaman çizelgesi: services/rating_service.py."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.user_views import user_summary
from app.core.database import get_db
from app.models.trust import NoShowDispute
from app.models.user import User
from app.schemas.rating import (
    AttendanceEntryOut,
    AttendanceOut,
    AttendanceUpdate,
    DisputeCreate,
    DisputeOut,
    RatingCreate,
    RatingOut,
    RatingTaskOut,
    RatingTasksOut,
)
from app.services import rating_service

router = APIRouter(prefix="/listings/{listingId}", tags=["ratings"])

ListingId = Annotated[uuid.UUID, Path(alias="listingId")]


def _attendance_out(view: rating_service.AttendanceView) -> AttendanceOut:
    return AttendanceOut(
        window_closes_at=view.window_closes_at,
        finalized=view.finalized,
        entries=[
            AttendanceEntryOut(user=user_summary(entry.user), status=entry.status)
            for entry in view.entries
        ],
    )


def dispute_out(dispute: NoShowDispute) -> DisputeOut:
    return DisputeOut(
        id=dispute.id,
        listing_id=dispute.listing_id,
        status=dispute.status,
        created_at=dispute.created_at,
    )


@router.get("/attendance", response_model=AttendanceOut)
def get_attendance(
    listing_id: ListingId,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AttendanceOut:
    """Yalnızca organizatör (FR-33). Kesinleşmeden işaretlenmeyenler `unmarked`, sonra
    `attended` görünür (FR-33.3)."""
    return _attendance_out(rating_service.get_attendance(db, listing_id, user))


@router.put("/attendance", response_model=AttendanceOut)
def mark_attendance(
    listing_id: ListingId,
    data: AttendanceUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AttendanceOut:
    """Yalnızca organizatör, bitişten sonraki 24 saatte (`ATTENDANCE_WINDOW_CLOSED`). No-show
    işaretlenen katılımcıya itiraz hakkıyla bildirim gider (FR-33.2, FR-57.1, FR-27.3)."""
    view = rating_service.mark_attendance(
        db, listing_id, user, [(entry.user_id, entry.status) for entry in data.entries]
    )
    return _attendance_out(view)


@router.get("/ratings/mine", response_model=RatingTasksOut)
def get_my_rating_tasks(
    listing_id: ListingId,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RatingTasksOut:
    """Puanlayabileceğim diğer katılımcılar; aldığım puanlar hiç gösterilmez (FR-34, FR-35)."""
    tasks = rating_service.rating_tasks(db, listing_id, user)
    return RatingTasksOut(
        window_open=tasks.window_open,
        window_closes_at=tasks.window_closes_at,
        attendees=[
            RatingTaskOut(user=user_summary(task.user), rated_by_me=task.rated_by_me)
            for task in tasks.attendees
        ],
    )


@router.post("/ratings", response_model=RatingOut, status_code=status.HTTP_201_CREATED)
def rate_attendee(
    listing_id: ListingId,
    data: RatingCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RatingOut:
    """Katılımcılar, diğer her katılımcıya bir kez, pencere açıkken (`NOT_AN_ATTENDEE`,
    `ALREADY_RATED`, `RATING_WINDOW_CLOSED`; FR-34)."""
    rating = rating_service.rate(db, listing_id, user, data.ratee_id, data.stars)
    return RatingOut(
        id=rating.id, ratee_id=rating.ratee_id, stars=rating.stars, created_at=rating.created_at
    )


@router.post("/no-show-dispute", response_model=DisputeOut, status_code=status.HTTP_201_CREATED)
def dispute_no_show(
    listing_id: ListingId,
    data: DisputeCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DisputeOut:
    """Yalnızca no-show işaretlenen katılımcı, puanlama penceresi kapanana kadar, ilan başına bir
    kez (`DISPUTE_ALREADY_EXISTS`). İtiraz moderasyon kuyruğuna düşer (FR-57.2)."""
    return dispute_out(rating_service.dispute_no_show(db, listing_id, user, data.explanation))
