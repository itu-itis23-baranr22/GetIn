"""ORM ilanını, bakan kullanıcıya göre ListingDetail ya da ListingSummary yanıtına çevirir
(FR-13)."""

from app.api.user_views import user_summary
from app.core import clock
from app.models.listing import Listing, ListingStatus
from app.models.participation import JoinRequestStatus
from app.models.user import User
from app.schemas.listing import (
    CategoryRef,
    ClubBadge,
    CostOut,
    ExactLocationOut,
    GeoPoint,
    ListingDetail,
    ListingSummary,
    PublicAreaOut,
    UniversityRef,
    ViewerRelation,
)
from app.services import listing_service, min_participants, participation_service, trust_service
from app.services.geo import distance_km


def _summary_values(listing: Listing, status: ListingStatus) -> dict:
    """ListingSummary ve ListingDetail'in ortak alanları (FR-13: tam nokta yok)."""
    return {
        "id": listing.id,
        "title": listing.title,
        "category": CategoryRef(id=listing.category.id, name=listing.category.name),
        "start_time": listing.start_time,
        "duration_minutes": listing.duration_minutes,
        "public_area": PublicAreaOut(
            district=listing.area_district,
            city=listing.area_city,
            center=GeoPoint(lat=listing.area_center_lat, lng=listing.area_center_lng),
        ),
        "capacity": listing.capacity,
        "places_left": max(listing.capacity - listing_service.taken_places(listing), 0),
        "waitlist_only": status is ListingStatus.FULL,
        "min_participants": listing.min_participants,
        "participant_count": min_participants.participant_count(listing),
        "difficulty": listing.difficulty,
        "cost": CostOut(
            type=listing.cost_type,
            amount_per_person=float(listing.cost_amount)
            if listing.cost_amount is not None
            else None,
            currency="TRY" if listing.cost_amount is not None else None,
        ),
        "join_mode": listing.join_mode,
        "audience": listing.audience,
        "status": status,
        "organizer": user_summary(listing.organizer),
    }


def listing_summary(
    listing: Listing,
    club: ClubBadge | None = None,
    point: tuple[float, float] | None = None,
) -> ListingSummary:
    """Keşif, arama ve önerilerdeki görünüm; `club` resmi kulüp etkinliğinin rozeti. `point`
    (enlem, boylam) verilirse ilçe merkezine tam km olarak mesafe de döner (FR-13.2)."""
    status = listing_service.effective_status(listing, clock.now())
    distance = None
    if point is not None:
        distance = round(distance_km(*point, listing.area_center_lat, listing.area_center_lng))
    return ListingSummary(**_summary_values(listing, status), club=club, distance_km=distance)


def club_badge(listing: Listing) -> ClubBadge | None:
    """FR-16.1: resmi etkinlikte kulübün adı ve rozeti."""
    club = listing.club
    return ClubBadge(id=club.id, name=club.name, logo_url=club.logo_url) if club else None


def listing_detail(listing: Listing, viewer: User | None) -> ListingDetail:
    status = listing_service.effective_status(listing, clock.now())
    exact = None
    if listing_service.can_see_exact_location(listing, viewer):
        exact = ExactLocationOut(
            lat=listing.location_lat, lng=listing.location_lng, address=listing.location_address
        )
    university = listing.restricted_university
    return ListingDetail(
        **_summary_values(listing, status),
        description=listing.description,
        exact_location=exact,
        requirements=listing.requirements,
        restricted_university=(
            UniversityRef(id=university.id, name=university.name) if university else None
        ),
        club=club_badge(listing),
        viewer=viewer_relation(listing, viewer),
        moderation_status=listing.moderation_status,
        created_at=listing.created_at,
        updated_at=listing.updated_at,
        cancelled_at=listing.cancelled_at,
        cancel_reason=min_participants.REASON if listing.cancelled_by_system else None,
    )


def viewer_relation(listing: Listing, viewer: User | None) -> ViewerRelation:
    """Bakan kullanıcının ilanla ilişkisi: organizatör, onaylı katılımcı, başvuran veya yok."""
    if listing_service.is_organizer(listing, viewer):
        return ViewerRelation(role="organizer")
    request = participation_service.request_of(listing, viewer)
    if request is None:
        return ViewerRelation(role="none")
    status = participation_service.effective_status(request, clock.now())
    if status is JoinRequestStatus.APPROVED:
        role = "participant"
    elif status in (
        JoinRequestStatus.PENDING,
        JoinRequestStatus.WAITLISTED,
        JoinRequestStatus.OFFERED,
    ):
        role = "applicant"
    else:
        role = "none"
    removal_reason = (
        trust_service.MODERATION_REMOVAL_REASON
        if status is JoinRequestStatus.REMOVED
        and request.reason == trust_service.MODERATION_REMOVAL_REASON
        else None
    )
    return ViewerRelation(
        role=role,
        join_request_id=request.id,
        join_request_status=status,
        removal_reason=removal_reason,
    )
