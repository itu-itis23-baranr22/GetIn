"""ORM katılım isteklerini API yanıtlarına çevirir."""

from app.api.user_views import user_summary
from app.core import clock
from app.models.participation import JoinRequest, JoinRequestStatus
from app.schemas.participation import JoinRequestOut, JoinRequestPage, ListingRef, WaitlistOffer
from app.services import listing_service, participation_service, trust_service

__all__ = ["join_request_out", "paginate", "user_summary"]


def join_request_out(request: JoinRequest) -> JoinRequestOut:
    now = clock.now()
    listing = request.listing
    status = participation_service.effective_status(request, now)
    offer = None
    if status is JoinRequestStatus.OFFERED:
        offer = WaitlistOffer(offered_at=request.offered_at, expires_at=request.offer_expires_at)
    removal_reason = (
        trust_service.MODERATION_REMOVAL_REASON
        if status is JoinRequestStatus.REMOVED
        and request.reason == trust_service.MODERATION_REMOVAL_REASON
        else None
    )
    return JoinRequestOut(
        id=request.id,
        listing=ListingRef(
            id=listing.id,
            title=listing.title,
            start_time=listing.start_time,
            status=listing_service.effective_status(listing, now),
        ),
        applicant=user_summary(request.applicant),
        message=request.message,
        status=status,
        waitlist_position=participation_service.waitlist_position(request),
        offer=offer,
        promoted_from_waitlist=request.promoted_from_waitlist,
        removal_reason=removal_reason,
        created_at=request.requested_at,
        updated_at=request.updated_at,
    )


def paginate(items: list[JoinRequest], page: int, page_size: int) -> JoinRequestPage:
    start = (page - 1) * page_size
    return JoinRequestPage(
        page=page,
        page_size=page_size,
        total_items=len(items),
        items=[join_request_out(r) for r in items[start : start + page_size]],
    )
