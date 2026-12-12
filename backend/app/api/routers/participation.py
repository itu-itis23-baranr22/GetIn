"""Katılım uç noktaları (WBS-9.1, #34; FR-22 – FR-26).

Organizatör: istekleri listeler, onaylar, reddeder, katılımcı çıkarır.
Başvuran: istek gönderir, geri çeker / ayrılır, bekleme listesi teklifini kabul eder veya reddeder.
"""

import uuid

from fastapi import APIRouter, Body, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.participation_views import join_request_out, paginate, user_summary
from app.core.database import get_db
from app.models.participation import JoinRequestStatus
from app.models.user import User
from app.schemas.participation import (
    JoinRequestCreate,
    JoinRequestOut,
    JoinRequestPage,
    Participant,
    ParticipantList,
    ReasonRequest,
    WithdrawResponse,
)
from app.services import participation_service as service

router = APIRouter(tags=["participation"])

StatusFilter = Query(default=None, alias="status")
PageQuery = Query(default=1, ge=1)
PageSizeQuery = Query(default=20, ge=1, le=100, alias="pageSize")


@router.post(
    "/listings/{listing_id}/join-requests",
    response_model=JoinRequestOut,
    status_code=status.HTTP_201_CREATED,
)
def create_join_request(
    listing_id: uuid.UUID,
    data: JoinRequestCreate | None = Body(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JoinRequestOut:
    """Sonuç: onay gerekiyorsa `pending`, açık ilanda `approved`, doluysa `waitlisted`."""
    request = service.create_request(db, listing_id, user, data.message if data else None)
    return join_request_out(request)


@router.get("/listings/{listing_id}/join-requests", response_model=JoinRequestPage)
def list_join_requests(
    listing_id: uuid.UUID,
    statuses: list[JoinRequestStatus] | None = StatusFilter,
    page: int = PageQuery,
    page_size: int = PageSizeQuery,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JoinRequestPage:
    """Yalnızca organizatör; alınma sırasına (bekleme listesi sırası) göre."""
    return paginate(service.requests_for_listing(db, listing_id, user, statuses), page, page_size)


@router.get("/listings/{listing_id}/participants", response_model=ParticipantList)
def list_participants(
    listing_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ParticipantList:
    """Yalnızca organizatör ve onaylı katılımcılar (FR-30, FR-53)."""
    listing, approved = service.participants(db, listing_id, user)
    return ParticipantList(
        organizer=user_summary(listing.organizer),
        items=[
            Participant(
                user=user_summary(r.applicant),
                join_request_id=r.id,
                approved_at=r.approved_at,
                promoted_from_waitlist=r.promoted_from_waitlist,
            )
            for r in approved
        ],
    )


@router.get("/users/me/join-requests", response_model=JoinRequestPage)
def list_my_join_requests(
    statuses: list[JoinRequestStatus] | None = StatusFilter,
    upcoming_only: bool = Query(default=True, alias="upcomingOnly"),
    page: int = PageQuery,
    page_size: int = PageSizeQuery,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JoinRequestPage:
    """İsteklerim ve katılımlarım; ilan başlangıcına göre, en yakını önce."""
    return paginate(service.my_requests(db, user, statuses, upcoming_only), page, page_size)


@router.post("/join-requests/{request_id}/approve", response_model=JoinRequestOut)
def approve(
    request_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> JoinRequestOut:
    return join_request_out(service.approve(db, request_id, user))


@router.post("/join-requests/{request_id}/reject", response_model=JoinRequestOut)
def reject(
    request_id: uuid.UUID,
    data: ReasonRequest | None = Body(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JoinRequestOut:
    return join_request_out(service.reject(db, request_id, user, data.reason if data else None))


@router.post("/join-requests/{request_id}/remove", response_model=JoinRequestOut)
def remove(
    request_id: uuid.UUID,
    data: ReasonRequest | None = Body(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JoinRequestOut:
    return join_request_out(service.remove(db, request_id, user, data.reason if data else None))


@router.post("/join-requests/{request_id}/withdraw", response_model=WithdrawResponse)
def withdraw(
    request_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> WithdrawResponse:
    """Başvuran, başlangıçtan önce; 24 saatten az kala ayrılmak son dakika iptalidir (FR-26)."""
    result = service.withdraw(db, request_id, user)
    return WithdrawResponse(
        join_request=join_request_out(result.request),
        last_minute_cancellation=result.last_minute_cancellation,
    )


@router.post("/join-requests/{request_id}/offer/accept", response_model=JoinRequestOut)
def accept_offer(
    request_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> JoinRequestOut:
    return join_request_out(service.accept_offer(db, request_id, user))


@router.post("/join-requests/{request_id}/offer/decline", response_model=JoinRequestOut)
def decline_offer(
    request_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> JoinRequestOut:
    return join_request_out(service.decline_offer(db, request_id, user))
