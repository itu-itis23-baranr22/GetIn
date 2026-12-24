"""Kullanıcı hesabı (FR-01, FR-03, FR-06), profili ve ilgi alanları (FR-04)."""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Enum,
    ForeignKey,
    Index,
    LargeBinary,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core import clock
from app.models.base import Base
from app.models.category import Category
from app.models.types import UtcDateTime

if TYPE_CHECKING:
    from app.models.university import University


class UserRole(StrEnum):
    """Hesap rolleri. Organizatör, doğrulanmış öğrenci ve kulüp yöneticisi ayrı hesap rolü
    değildir; ilan, doğrulama ve kulüp kayıtlarından çıkar (Requirements Spec, 2.1 notları)."""

    PARTICIPANT = "participant"
    MODERATOR = "moderator"


class BioStatus(StrEnum):
    """Bio'nun moderasyon durumu (API sözleşmesi: ModerationStatus; FR-45, FR-49)."""

    VISIBLE = "visible"
    # Moderasyon işaretledi; moderatör karar verene kadar diğer kullanıcılardan gizli.
    UNDER_REVIEW = "under_review"
    REMOVED = "removed"


class ExperienceLevel(StrEnum):
    """Bir ilgi alanındaki deneyim seviyesi (FR-04; API sözleşmesi: Level)."""

    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


def _string_enum(enum_class: type[StrEnum]) -> Enum:
    """Değeri VARCHAR olarak saklar; izin verilen değerleri tablodaki CHECK kısıtı denetler."""
    return Enum(
        enum_class,
        native_enum=False,
        create_constraint=False,
        length=20,
        values_callable=lambda members: [member.value for member in members],
    )


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
        # FR-56: bir okul adresi yalnızca bir hesapta doğrulanabilir.
        UniqueConstraint("student_email_hash", name="uq_users_student_email_hash"),
        CheckConstraint("role IN ('participant', 'moderator')", name="ck_users_role"),
        CheckConstraint(
            "bio_status IN ('visible', 'under_review', 'removed')", name="ck_users_bio_status"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    # Her zaman strip + lower ile kaydedilir (FR-01); karşılaştırmalar bu sütunla yapılır.
    email: Mapped[str] = mapped_column(String(254))
    password_hash: Mapped[str] = mapped_column(String(60))
    display_name: Mapped[str] = mapped_column(String(60))
    role: Mapped[UserRole] = mapped_column(
        Enum(
            UserRole,
            native_enum=False,
            create_constraint=False,
            length=20,
            values_callable=lambda roles: [role.value for role in roles],
        ),
        default=UserRole.PARTICIPANT,
        server_default=UserRole.PARTICIPANT.value,
    )
    created_at: Mapped[datetime] = mapped_column(
        UtcDateTime, default=lambda: clock.now(), server_default=func.now()
    )

    # Doğrulanmış öğrenci (FR-07, FR-08). Okul adresinin kendisi değil, anahtarlı hash'i
    # saklanır (security.email_fingerprint); rozet için üniversite yeterlidir.
    verified_university_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("universities.id", name="fk_users_verified_university_id")
    )
    student_email_hash: Mapped[str | None] = mapped_column(String(64))
    verified_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    # Şifre sıfırlanınca bu andan önce verilmiş token'lar geçersiz olur (FR-05).
    sessions_valid_from: Mapped[datetime | None] = mapped_column(UtcDateTime)

    # Askıya alma ve ban (FR-50). banned_at doluysa süresiz; suspended_until geçmişse aktif.
    suspended_until: Mapped[datetime | None] = mapped_column(UtcDateTime)
    banned_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    suspension_reason: Mapped[str | None] = mapped_column(String(500))

    verified_university: Mapped["University | None"] = relationship(lazy="joined")

    # Hesap silindiyse dolu (FR-06). Satır silinmez, kişisel veriler silinir: ilanlar, mesajlar
    # ve verilen puanlar "deleted user" adıyla kalabilsin. Ayrıntı: services/account_service.py.
    deleted_at: Mapped[datetime | None] = mapped_column(UtcDateTime, default=None)

    # Profil (FR-04). 2083: Pydantic HttpUrl'ün kabul ettiği en uzun adres; şema adresin
    # kaydedilen (yüzde kodlanmış) hâlini de bu sınırla denetler (schemas/user.py).
    photo_url: Mapped[str | None] = mapped_column(String(2083))
    bio: Mapped[str | None] = mapped_column(String(500))
    bio_status: Mapped[BioStatus] = mapped_column(
        _string_enum(BioStatus), default=BioStatus.VISIBLE, server_default=BioStatus.VISIBLE.value
    )
    # Profil yanıtlarının hepsinde gerekir; kullanıcıyla birlikte tek sorguda yüklenir.
    interests: Mapped[list["UserInterest"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", lazy="selectin"
    )
    # Yüklenmiş profil fotoğrafı (#167). photoUrl için yalnızca sha256 gerekir; resmin kendisi
    # (`data`) ertelenmiş sütundur, listelerde okunmaz.
    photo: Mapped["UserPhoto | None"] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, lazy="selectin"
    )

    def is_suspended_at(self, moment: datetime) -> bool:
        """FR-50: kullanıcı o anda banlı veya askıda mı."""
        return self.banned_at is not None or (
            self.suspended_until is not None and self.suspended_until > moment
        )

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None


class UserInterest(Base):
    """Kullanıcının bir kategorideki ilgi alanı ve deneyim seviyesi (FR-04)."""

    __tablename__ = "user_interests"
    __table_args__ = (
        CheckConstraint(
            "experience_level IN ('beginner', 'intermediate', 'advanced')",
            name="ck_user_interests_experience_level",
        ),
        Index("ix_user_interests_category_id", "category_id"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE", name="fk_user_interests_user_id"),
        primary_key=True,
    )
    # Kategoriler silinmez; ilgi alanı olan bir kategori silinemez.
    category_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("categories.id", ondelete="RESTRICT", name="fk_user_interests_category_id"),
        primary_key=True,
    )
    experience_level: Mapped[ExperienceLevel] = mapped_column(_string_enum(ExperienceLevel))

    user: Mapped[User] = relationship(back_populates="interests")
    category: Mapped[Category] = relationship(lazy="joined")


class UserPhoto(Base):
    """Yüklenmiş profil fotoğrafı (#167): 256x256 JPEG, metadata'sız. Render diski kalıcı
    olmadığı ve ayrı bir depolama servisi kullanılmadığı için veritabanında tutulur."""

    __tablename__ = "user_photos"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE", name="fk_user_photos_user_id"),
        primary_key=True,
    )
    data: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    content_type: Mapped[str] = mapped_column(String(20))
    # Resmin sha256'sı (hex): ETag ve photoUrl'deki `v` sürüm parametresi.
    sha256: Mapped[str] = mapped_column(String(64))
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime)
