"""İlan uç noktaları: oluşturma, görüntüleme, düzenleme ve iptal (WBS-6.1, #28); açıklamadan
form doldurma (WBS-13.1, #48); keşif ve arama (WBS-8.1, #33). Katılım: routers/participation.py.
"""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Body, Depends, Query, Request, Response, status
from pydantic import AwareDatetime
from sqlalchemy.orm import Session

from app.api.club_views import club_badges
from app.api.deps import (
    get_current_user,
    get_listing_extractor,
    get_moderation_service,
    get_optional_user,
)
from app.api.listing_views import listing_detail, listing_summary
from app.core.database import get_db
from app.listing_ai import ListingExtractor
from app.listing_ai import service as listing_ai_service
from app.models.listing import Difficulty, ListingStatus
from app.models.user import User
from app.moderation import ModerationService
from app.schemas.listing import (
    CancelListingRequest,
    CancelListingResponse,
    ListingCreateRequest,
    ListingDetail,
    ListingDraft,
    ListingPage,
    ListingUpdateRequest,
    ParseDescriptionRequest,
)
from app.services import listing_search, listing_service

router = APIRouter(prefix="/listings", tags=["listings"])


def listing_filters(
    q: Annotated[str | None, Query(max_length=100)] = None,
    category: Annotated[list[uuid.UUID] | None, Query()] = None,
    start_from: Annotated[AwareDatetime | None, Query(alias="from")] = None,
    start_to: Annotated[AwareDatetime | None, Query(alias="to")] = None,
    difficulty: Annotated[list[Difficulty] | None, Query()] = None,
    free_only: Annotated[bool, Query(alias="freeOnly")] = False,
    max_cost: Annotated[float | None, Query(alias="maxCost", ge=0, allow_inf_nan=False)] = None,
    lat: Annotated[float | None, Query(ge=-90, le=90, allow_inf_nan=False)] = None,
    lng: Annotated[float | None, Query(ge=-180, le=180, allow_inf_nan=False)] = None,
    radius_km: Annotated[
        float | None, Query(alias="radiusKm", ge=1, le=100, allow_inf_nan=False)
    ] = None,
    club_id: Annotated[uuid.UUID | None, Query(alias="clubId")] = None,
    organizer: Annotated[Literal["me"] | None, Query()] = None,
    statuses: Annotated[list[ListingStatus] | None, Query(alias="status")] = None,
) -> listing_search.ListingFilters:
    return listing_search.ListingFilters(
        q=q,
        categories=category or (),
        start_from=start_from,
        start_to=start_to,
        difficulties=difficulty or (),
        free_only=free_only,
        max_cost=max_cost,
        lat=lat,
        lng=lng,
        radius_km=radius_km,
        club_id=club_id,
        own_only=organizer == "me",
        statuses=statuses or (),
    )


@router.get("", response_model=ListingPage)
def list_listings(
    filters: listing_search.ListingFilters = Depends(listing_filters),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    viewer: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> ListingPage:
    """Yaklaşan açık ve dolu ilanlar, başlangıca göre (FR-18 – FR-21); `organizer=me` ile çağıranın
    her durumdaki ilanları, en yenisi önce. Mesafeler ilçe merkezinedir (FR-13)."""
    listings, total = listing_search.search(db, viewer, filters, page, page_size)
    clubs = club_badges(db, (listing.club_id for listing in listings))
    return ListingPage(
        page=page,
        page_size=page_size,
        total_items=total,
        items=[
            listing_summary(listing, clubs.get(listing.club_id), filters.point)
            for listing in listings
        ],
    )


@router.post("", response_model=ListingDetail, status_code=status.HTTP_201_CREATED)
def create_listing(
    data: ListingCreateRequest,
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    moderation: ModerationService = Depends(get_moderation_service),
) -> ListingDetail:
    """İlanı yayımlar; çağıran organizatör olur (FR-10, FR-09, FR-55, FR-44, FR-45)."""
    listing = listing_service.create_listing(db, user, data, moderation)
    response.headers["Location"] = f"{request.url.path}/{listing.id}"
    return listing_detail(listing, user)


@router.post("/parse-description", response_model=ListingDraft)
def parse_description(
    data: ParseDescriptionRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    extractor: ListingExtractor | None = Depends(get_listing_extractor),
) -> ListingDraft:
    """Açıklamadan ilan formunu doldurur; hiçbir şey kaydedilmez veya yayımlanmaz (FR-41 –
    FR-43). Günde 20 istek (NFR-15.2, 429); yapay zekâ yoksa 503 ve form elle doldurulur."""
    return listing_ai_service.parse_description(db, user, data.text, extractor)


@router.get("/{listing_id}", response_model=ListingDetail)
def get_listing(
    listing_id: uuid.UUID,
    viewer: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> ListingDetail:
    """Tam buluşma noktası yalnızca organizatöre (ve onaylı katılımcılara) döner (FR-13)."""
    listing = listing_service.get_visible_listing(db, listing_id, viewer)
    return listing_detail(listing, viewer)


@router.patch("/{listing_id}", response_model=ListingDetail)
def update_listing(
    listing_id: uuid.UUID,
    data: ListingUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    moderation: ModerationService = Depends(get_moderation_service),
) -> ListingDetail:
    """Yalnızca organizatör, başlangıçtan önce (FR-11, FR-23, FR-44, FR-45)."""
    result = listing_service.update_listing(db, listing_id, user, data, moderation)
    return listing_detail(result.listing, user)


@router.post("/{listing_id}/cancel", response_model=CancelListingResponse)
def cancel_listing(
    listing_id: uuid.UUID,
    data: CancelListingRequest | None = Body(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CancelListingResponse:
    """Yalnızca organizatör, başlangıçtan önce (FR-12, FR-37)."""
    reason = data.reason if data else None
    result = listing_service.cancel_listing(db, listing_id, user, reason)
    return CancelListingResponse(
        listing=listing_detail(result.listing, user),
        late_cancellation=result.late_cancellation,
        notified_users=result.notified_users,
    )
