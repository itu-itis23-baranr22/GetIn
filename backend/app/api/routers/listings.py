"""İlan uç noktaları: oluşturma, görüntüleme, düzenleme ve iptal (WBS-6.1, #28); açıklamadan
form doldurma (WBS-13.1, #48).

`GET /listings` şimdilik yalnızca `clubId` ile kulüp sayfasındaki etkinlikleri döner (FR-17.1,
#40); keşif ve arama filtreleri WBS-8.1'de (#33) eklenecek.
"""

import uuid

from fastapi import APIRouter, Body, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import (
    get_current_user,
    get_listing_extractor,
    get_moderation_service,
    get_optional_user,
)
from app.api.listing_views import club_badge, listing_detail, listing_summary
from app.core.database import get_db
from app.listing_ai import ListingExtractor
from app.listing_ai import service as listing_ai_service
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
from app.services import listing_service

router = APIRouter(prefix="/listings", tags=["listings"])


@router.get("", response_model=ListingPage)
def list_club_events(
    club_id: uuid.UUID = Query(alias="clubId"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    _viewer: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> ListingPage:
    """Kulübün yaklaşan resmi etkinlikleri (FR-17.1, US-15-S3). Keşif (#33) gelene kadar `clubId`
    zorunludur."""
    items, total = listing_service.club_events(db, club_id, page, page_size)
    return ListingPage(
        page=page,
        page_size=page_size,
        total_items=total,
        items=[listing_summary(listing, club_badge(listing)) for listing in items],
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
