"""Kullanıcı şemaları (API sözleşmesi: CurrentUser, VerifiedStudentBadge, hesap silme isteği)."""

import uuid
from datetime import datetime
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


class VerifiedStudentBadge(CamelModel):
    """Doğrulanmış öğrenci rozeti (FR-08); yalnızca doğrulanmış kullanıcılarda bulunur."""

    university_id: uuid.UUID
    university_name: str

    @classmethod
    def of(cls, user: User) -> "VerifiedStudentBadge | None":
        university = user.verified_university
        if university is None:
            return None
        return cls(university_id=university.id, university_name=university.name)


class StudentVerificationPending(CamelModel):
    """Gönderilmiş ama henüz açılmamış doğrulama linki (FR-07)."""

    email: EmailStr
    expires_at: IstanbulDateTime


class CurrentUser(CamelModel):
    """Giriş yapmış kullanıcının kendi profili.

    Profil alanları (fotoğraf, bio, ilgi alanları) WBS-4.2'de gelecek; o zamana kadar boş döner.
    """

    id: uuid.UUID
    email: EmailStr
    display_name: str
    photo_url: str | None = None
    bio: str | None = None
    bio_status: Literal["visible", "under_review", "removed"] = "visible"
    interests: list[dict] = []
    verified_student: VerifiedStudentBadge | None = None
    pending_student_verification: StudentVerificationPending | None = None
    trust: Trust = Trust()
    is_moderator: bool
    member_since: IstanbulDateTime

    @classmethod
    def from_user(cls, user: User, pending: tuple[str, datetime] | None = None) -> "CurrentUser":
        """`pending`: bekleyen doğrulama isteğinin (adres, son geçerlilik zamanı)."""
        return cls(
            id=user.id,
            email=user.email,
            display_name=user.display_name,
            verified_student=VerifiedStudentBadge.of(user),
            pending_student_verification=(
                StudentVerificationPending(email=pending[0], expires_at=pending[1])
                if pending
                else None
            ),
            is_moderator=user.role == UserRole.MODERATOR,
            member_since=user.created_at,
        )


class DeleteAccountRequest(CamelModel):
    """Hesap silme onayı: kullanıcının şu anki şifresi (FR-06.1, NFR-09.2)."""

    password: str = Field(min_length=1)
