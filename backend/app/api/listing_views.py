"""ORM ilanını, bakan kullanıcıya göre ListingDetail yanıtına çevirir (FR-13)."""

from app.core import clock
from app.models.listing import Listing, ListingStatus
from app.models.user import User
from app.schemas.listing import (
    CategoryRef,
    CostOut,
    ExactLocationOut,
    GeoPoint,
    ListingDetail,
    PublicAreaOut,
    UniversityRef,
    UserSummary,
    ViewerRelation,
)
from app.schemas.user import VerifiedStudentBadge
from app.services import listing_service


def listing_detail(listing: Listing, viewer: User | None) -> ListingDetail:
    status = listing_service.effective_status(listing, clock.now())
    exact = None
    if listing_service.can_see_exact_location(listing, viewer):
        exact = ExactLocationOut(
            lat=listing.location_lat, lng=listing.location_lng, address=listing.location_address
        )
    university = listing.restricted_university
    return ListingDetail(
        id=listing.id,
        title=listing.title,
        category=CategoryRef(id=listing.category.id, name=listing.category.name),
        start_time=listing.start_time,
        duration_minutes=listing.duration_minutes,
        public_area=PublicAreaOut(
            district=listing.area_district,
            city=listing.area_city,
            center=GeoPoint(lat=listing.area_center_lat, lng=listing.area_center_lng),
        ),
        capacity=listing.capacity,
        places_left=max(listing.capacity - listing_service.taken_places(listing), 0),
        waitlist_only=status is ListingStatus.FULL,
        difficulty=listing.difficulty,
        cost=CostOut(
            type=listing.cost_type,
            amount_per_person=float(listing.cost_amount)
            if listing.cost_amount is not None
            else None,
            currency="TRY" if listing.cost_amount is not None else None,
        ),
        join_mode=listing.join_mode,
        audience=listing.audience,
        status=status,
        organizer=UserSummary(
            id=listing.organizer.id,
            display_name=listing.organizer.display_name,
            verified_student=VerifiedStudentBadge.of(listing.organizer),
        ),
        description=listing.description,
        exact_location=exact,
        requirements=listing.requirements,
        restricted_university=(
            UniversityRef(id=university.id, name=university.name) if university else None
        ),
        viewer=ViewerRelation(
            role="organizer" if listing_service.is_organizer(listing, viewer) else "none"
        ),
        moderation_status=listing.moderation_status,
        created_at=listing.created_at,
        updated_at=listing.updated_at,
        cancelled_at=listing.cancelled_at,
    )
