"""Kullanıcı şemaları (API sözleşmesi: CurrentUser, hesap silme isteği)."""

import uuid
from typing import Literal

from pydantic import EmailStr, Field

from app.models.user import User, UserRole
from app.schemas.common import CamelModel, IstanbulDateTime


class Trust(CamelModel):
    """Güven puanı. Puanlama (#49) gelene kadar herkes "New member"dır (FR-35)."""

    score: float | None = None
    rating_count: int = 0
    is_new_member: bool = True
    often_cancels: bool = False


class CurrentUser(CamelModel):
    """Giriş yapmış kullanıcının kendi profili.

    Profil alanları (fotoğraf, bio, ilgi alanları) WBS-4.2'de, öğrenci doğrulaması #24'ün
    diğer kısmında gelecek; o zamana kadar boş döner.
    """

    id: uuid.UUID
    email: EmailStr
    display_name: str
    photo_url: str | None = None
    bio: str | None = None
    bio_status: Literal["visible", "under_review", "removed"] = "visible"
    interests: list[dict] = []
    verified_student: dict | None = None
    pending_student_verification: dict | None = None
    trust: Trust = Trust()
    is_moderator: bool
    member_since: IstanbulDateTime

    @classmethod
    def from_user(cls, user: User) -> "CurrentUser":
        return cls(
            id=user.id,
            email=user.email,
            display_name=user.display_name,
            is_moderator=user.role == UserRole.MODERATOR,
            member_since=user.created_at,
        )


class DeleteAccountRequest(CamelModel):
    """Hesap silme onayı: kullanıcının şu anki şifresi (FR-06.1, NFR-09.2)."""

    password: str = Field(min_length=1)
