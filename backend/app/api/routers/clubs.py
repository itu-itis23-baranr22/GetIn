"""Kulüp uç noktaları (FR-14, FR-17; US-13). Moderatör kararı /moderation altında (FR-51).

Kulüp listesi, üyelik istekleri ve üye yönetimi #40 ile eklenecek.
"""

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.club_views import club_out
from app.api.deps import get_current_user, get_optional_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.club import ClubCreate, ClubOut
from app.services import club_service as service

router = APIRouter(prefix="/clubs", tags=["clubs"])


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
