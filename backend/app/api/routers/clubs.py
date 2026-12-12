"""Kulüp uç noktaları (FR-14 – FR-17; US-13, US-14, US-34). Moderatör kararı /moderation altında
(FR-51); resmi etkinlikler `POST /listings` (`clubId`) ile yayımlanır (FR-16)."""

import uuid

from fastapi import APIRouter, Body, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.club_views import club_out, member_out, membership_request_out
from app.api.deps import get_current_user, get_optional_user
from app.core.database import get_db
from app.models.club import ClubRole, MembershipRequestStatus
from app.models.user import User
from app.schemas.club import (
    ClubCreate,
    ClubMemberOut,
    ClubMemberPage,
    ClubMemberUpdate,
    ClubOut,
    ClubPage,
    MembershipRequestCreate,
    MembershipRequestOut,
    MembershipRequestPage,
)
from app.services import club_service as service

router = APIRouter(prefix="/clubs", tags=["clubs"])

PageQuery = Query(default=1, ge=1)
PageSizeQuery = Query(default=20, ge=1, le=100, alias="pageSize")


@router.get("", response_model=ClubPage)
def list_clubs(
    q: str | None = Query(default=None, max_length=100),
    university_id: uuid.UUID | None = Query(default=None, alias="universityId"),
    page: int = PageQuery,
    page_size: int = PageSizeQuery,
    viewer: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> ClubPage:
    """FR-17, FR-14.2: yalnızca onaylanmış kulüpler, ada göre. Arama Türkçe harflere ve büyük/küçük
    harfe duyarsızdır."""
    clubs, total = service.list_active(db, q, university_id, page, page_size)
    return ClubPage(
        page=page,
        page_size=page_size,
        total_items=total,
        items=[club_out(db, club, viewer) for club in clubs],
    )


@router.post("", response_model=ClubOut, status_code=status.HTTP_201_CREATED)
def request_club(
    data: ClubCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> ClubOut:
    """FR-14.1, US-13-S1/S3: yalnızca doğrulanmış öğrenci; kulüp `pending` olarak moderasyon
    kuyruğuna girer ve onaylanana kadar başkalarına görünmez."""
    club = service.request_club(db, user, data.name, data.university_id, data.description)
    return club_out(db, club, user)


@router.get("/{club_id}", response_model=ClubOut)
def get_club(
    club_id: uuid.UUID,
    viewer: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> ClubOut:
    """FR-14.2, FR-17.1: aktif kulüp herkese; bekleyen veya reddedilen kulüp yalnızca
    başvurana ve moderatörlere görünür."""
    return club_out(db, service.get_visible(db, club_id, viewer), viewer)


@router.get("/{club_id}/membership-requests", response_model=MembershipRequestPage)
def list_membership_requests(
    club_id: uuid.UUID,
    status_filter: MembershipRequestStatus | None = Query(default=None, alias="status"),
    page: int = PageQuery,
    page_size: int = PageSizeQuery,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MembershipRequestPage:
    """FR-15.1: yalnızca kulüp yöneticileri; en eski önce."""
    items, total = service.membership_requests(db, club_id, user, status_filter, page, page_size)
    return MembershipRequestPage(
        page=page,
        page_size=page_size,
        total_items=total,
        items=[membership_request_out(item) for item in items],
    )


@router.post(
    "/{club_id}/membership-requests",
    response_model=MembershipRequestOut,
    status_code=status.HTTP_201_CREATED,
)
def request_membership(
    club_id: uuid.UUID,
    data: MembershipRequestCreate | None = Body(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MembershipRequestOut:
    """FR-17.2, US-34-S2: istek kulüp yöneticilerine bildirilir (FR-27.1)."""
    message = data.message if data else None
    return membership_request_out(service.request_membership(db, club_id, user, message))


@router.post(
    "/{club_id}/membership-requests/{request_id}/accept", response_model=MembershipRequestOut
)
def accept_membership_request(
    club_id: uuid.UUID,
    request_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MembershipRequestOut:
    """FR-15.1, US-14-S1: yalnızca kulüp yöneticileri; isteyen üye olur."""
    request = service.decide_membership(db, club_id, request_id, user, accept=True)
    return membership_request_out(request)


@router.post(
    "/{club_id}/membership-requests/{request_id}/reject", response_model=MembershipRequestOut
)
def reject_membership_request(
    club_id: uuid.UUID,
    request_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MembershipRequestOut:
    """FR-15.1: yalnızca kulüp yöneticileri."""
    request = service.decide_membership(db, club_id, request_id, user, accept=False)
    return membership_request_out(request)


@router.get("/{club_id}/members", response_model=ClubMemberPage)
def list_members(
    club_id: uuid.UUID,
    page: int = PageQuery,
    page_size: int = PageSizeQuery,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClubMemberPage:
    """FR-15, FR-17: önce yöneticiler, sonra katılma tarihine göre."""
    items, total = service.members(db, club_id, user, page, page_size)
    return ClubMemberPage(
        page=page,
        page_size=page_size,
        total_items=total,
        items=[member_out(item) for item in items],
    )


# `/members/me`, `/members/{user_id}`'den önce tanımlanmalı.
@router.delete("/{club_id}/members/me", status_code=status.HTTP_204_NO_CONTENT)
def leave_club(
    club_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    """FR-15.5: son yönetici ayrılamaz (`LAST_ADMIN`)."""
    service.leave(db, club_id, user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch("/{club_id}/members/{user_id}", response_model=ClubMemberOut)
def update_member(
    club_id: uuid.UUID,
    user_id: uuid.UUID,
    data: ClubMemberUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClubMemberOut:
    """FR-15.3, FR-15.5: yalnızca kulüp yöneticileri; son yöneticinin rolü düşürülemez."""
    return member_out(service.set_role(db, club_id, user, user_id, ClubRole(data.role)))


@router.delete("/{club_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(
    club_id: uuid.UUID,
    user_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """FR-15.2, FR-15.5: yalnızca kulüp yöneticileri; son yönetici çıkarılamaz."""
    service.remove_member(db, club_id, user, user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
