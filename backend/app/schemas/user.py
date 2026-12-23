"""Kullanıcı ve profil şemaları (API sözleşmesi: CurrentUser, PublicProfile, Interest,
UpdateProfileRequest, VerifiedStudentBadge, hesap silme isteği)."""

import uuid
from datetime import datetime

from pydantic import EmailStr, Field, HttpUrl, field_validator, model_validator

from app.models.user import BioStatus, ExperienceLevel, User, UserInterest, UserRole
from app.schemas.common import CamelModel, IstanbulDateTime
from app.services.photo_service import photo_url

MAX_DISPLAY_NAME_LENGTH = 60
MAX_BIO_LENGTH = 500
MAX_INTERESTS = 20
# users.photo_url VARCHAR(2083).
MAX_PHOTO_URL_LENGTH = 2083
# strip() bunları silmez (boşluk sayılmazlar) ama ekranda hiçbir şey göstermezler.
INVISIBLE_CHARACTERS = frozenset("\u200b\u200c\u200d\u2060\ufeff")


class Trust(CamelModel):
    """Güven puanı (FR-35, FR-36, FR-54); services/trust_service.trust_of hesaplar. En az 3 puan
    sayılana kadar `score` null ve `isNewMember` true'dur. Tek tek puanlar hiç dönmez."""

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


class Interest(CamelModel):
    category_id: uuid.UUID
    category_name: str
    experience_level: ExperienceLevel


def _interests(user: User) -> list[Interest]:
    """İlgi alanları kategori adına göre sıralı."""
    ordered: list[UserInterest] = sorted(user.interests, key=lambda item: item.category.name)
    return [
        Interest(
            category_id=item.category_id,
            category_name=item.category.name,
            experience_level=item.experience_level,
        )
        for item in ordered
    ]


class CurrentUser(CamelModel):
    """Giriş yapmış kullanıcının kendi profili. Bio, durumu ne olursa olsun sahibine gösterilir."""

    id: uuid.UUID
    email: EmailStr
    display_name: str
    photo_url: str | None = None
    bio: str | None = None
    bio_status: BioStatus = BioStatus.VISIBLE
    interests: list[Interest] = []
    verified_student: VerifiedStudentBadge | None = None
    pending_student_verification: StudentVerificationPending | None = None
    trust: Trust = Trust()
    is_moderator: bool
    member_since: IstanbulDateTime

    @classmethod
    def from_user(
        cls,
        user: User,
        pending: tuple[str, datetime] | None = None,
        trust: Trust | None = None,
    ) -> "CurrentUser":
        """`pending`: bekleyen doğrulama isteğinin (adres, son geçerlilik zamanı)."""
        return cls(
            id=user.id,
            email=user.email,
            display_name=user.display_name,
            photo_url=photo_url(user),
            bio=user.bio,
            bio_status=user.bio_status,
            interests=_interests(user),
            verified_student=VerifiedStudentBadge.of(user),
            pending_student_verification=(
                StudentVerificationPending(email=pending[0], expires_at=pending[1])
                if pending
                else None
            ),
            trust=trust or Trust(),
            is_moderator=user.role == UserRole.MODERATOR,
            member_since=user.created_at,
        )


class PublicProfile(CamelModel):
    """Başka bir kullanıcının herkese açık profili (FR-53.1): e-posta ve konum yok."""

    id: uuid.UUID
    display_name: str
    photo_url: str | None
    # İncelemedeki ya da moderatörün kaldırdığı bio diğer kullanıcılara gösterilmez (FR-45).
    bio: str | None
    interests: list[Interest]
    verified_student: VerifiedStudentBadge | None = None
    # Güven puanı ve "Often cancels" rozeti (FR-35, FR-36, FR-54).
    trust: Trust = Trust()
    member_since: IstanbulDateTime
    # Bakan kullanıcı bu kişiyi engellemiş mi (FR-38).
    is_blocked_by_me: bool = False

    @classmethod
    def from_user(
        cls, user: User, trust: Trust | None = None, is_blocked_by_me: bool = False
    ) -> "PublicProfile":
        return cls(
            id=user.id,
            display_name=user.display_name,
            photo_url=photo_url(user),
            bio=user.bio if user.bio_status == BioStatus.VISIBLE else None,
            interests=_interests(user),
            verified_student=VerifiedStudentBadge.of(user),
            trust=trust or Trust(),
            member_since=user.created_at,
            is_blocked_by_me=is_blocked_by_me,
        )


class InterestInput(CamelModel):
    category_id: uuid.UUID
    experience_level: ExperienceLevel


class UpdateProfileRequest(CamelModel):
    """Yalnızca gönderilen alanlar değişir (`model_fields_set`). `photoUrl` ve `bio` null ile
    silinir; `displayName` ve `interests` null olamaz."""

    display_name: str | None = Field(default=None, min_length=1, max_length=MAX_DISPLAY_NAME_LENGTH)
    photo_url: HttpUrl | None = None
    bio: str | None = Field(default=None, max_length=MAX_BIO_LENGTH)
    # Listenin tamamını değiştirir.
    interests: list[InterestInput] | None = Field(default=None, max_length=MAX_INTERESTS)

    @field_validator("display_name", "bio", mode="before")
    @classmethod
    def strip_text(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("bio")
    @classmethod
    def blank_bio_is_no_bio(cls, value: str | None) -> str | None:
        return value or None

    @field_validator("display_name")
    @classmethod
    def display_name_is_required(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("Display name cannot be removed.")
        if all(char.isspace() or char in INVISIBLE_CHARACTERS for char in value):
            raise ValueError("Display name must contain visible characters.")
        return value

    @field_validator("photo_url")
    @classmethod
    def photo_url_fits(cls, value: HttpUrl | None) -> HttpUrl | None:
        # HttpUrl'ün uzunluk sınırı girişe uygulanır; kaydedilen str(value) ise Türkçe karakterleri
        # %C3%BC gibi açtığı için daha uzun olabilir.
        if value is not None and len(str(value)) > MAX_PHOTO_URL_LENGTH:
            raise ValueError(f"Photo URL must be at most {MAX_PHOTO_URL_LENGTH} characters.")
        return value

    @field_validator("interests")
    @classmethod
    def each_category_once(cls, value: list[InterestInput] | None) -> list[InterestInput]:
        if value is None:
            raise ValueError("Interests cannot be null; send [] to remove all interests.")
        category_ids = [interest.category_id for interest in value]
        if len(category_ids) != len(set(category_ids)):
            raise ValueError("Each category can be chosen only once.")
        return value

    @model_validator(mode="after")
    def something_to_change(self) -> "UpdateProfileRequest":
        if not self.model_fields_set:
            raise ValueError(
                "Send at least one of displayName, photoUrl, bio or interests to change."
            )
        return self


class DeleteAccountRequest(CamelModel):
    """Hesap silme onayı: kullanıcının şu anki şifresi (FR-06.1, NFR-09.2)."""

    password: str = Field(min_length=1)
