"""Kullanıcı ve profil uç noktaları (US-04, US-05). Hesap silme (US-06) ayrı bir işte."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Path
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_moderation_service
from app.core.database import get_db
from app.models.user import User
from app.moderation import ModerationService
from app.schemas.user import CurrentUser, PublicProfile, UpdateProfileRequest
from app.services import profile_service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=CurrentUser)
def get_me(user: User = Depends(get_current_user)) -> CurrentUser:
    return CurrentUser.from_user(user)


@router.patch("/me", response_model=CurrentUser)
def update_me(
    data: UpdateProfileRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    moderation: ModerationService = Depends(get_moderation_service),
) -> CurrentUser:
    """Yalnızca gönderilen alanlar değişir; `interests` listenin tamamını değiştirir. Değişen bio
    moderasyondan geçer; işaretlenirse `bioStatus` `under_review` olur (FR-04, FR-44, FR-45)."""
    return CurrentUser.from_user(profile_service.update_profile(db, user, data, moderation))


@router.get("/{userId}", response_model=PublicProfile)
def get_public_profile(
    user_id: Annotated[uuid.UUID, Path(alias="userId")],
    _viewer: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PublicProfile:
    """Herkese açık profil; giriş yapmamış ziyaretçiler profil göremez (FR-53)."""
    return PublicProfile.from_user(profile_service.get_public_profile(db, user_id))
