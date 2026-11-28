"""Kullanıcı hesabı (FR-01, FR-03, FR-06)."""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Enum, ForeignKey, String, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core import clock
from app.models.base import Base
from app.models.types import UtcDateTime

if TYPE_CHECKING:
    from app.models.university import University


class UserRole(StrEnum):
    """Hesap rolleri. Organizatör, doğrulanmış öğrenci ve kulüp yöneticisi ayrı hesap rolü
    değildir; ilan, doğrulama ve kulüp kayıtlarından çıkar (Requirements Spec, 2.1 notları)."""

    PARTICIPANT = "participant"
    MODERATOR = "moderator"


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
        # FR-56: bir okul adresi yalnızca bir hesapta doğrulanabilir.
        UniqueConstraint("student_email_hash", name="uq_users_student_email_hash"),
        CheckConstraint("role IN ('participant', 'moderator')", name="ck_users_role"),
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

    def is_suspended_at(self, moment: datetime) -> bool:
        """FR-50: kullanıcı o anda banlı veya askıda mı."""
        return self.banned_at is not None or (
            self.suspended_until is not None and self.suspended_until > moment
        )

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None
