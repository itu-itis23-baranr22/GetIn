"""Kullanıcı hesabı (FR-01, FR-03, FR-06)."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, Enum, String, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core import clock
from app.models.base import Base
from app.models.types import UtcDateTime


class UserRole(StrEnum):
    """Hesap rolleri. Organizatör, doğrulanmış öğrenci ve kulüp yöneticisi ayrı hesap rolü
    değildir; ilan, doğrulama ve kulüp kayıtlarından çıkar (Requirements Spec, 2.1 notları)."""

    PARTICIPANT = "participant"
    MODERATOR = "moderator"


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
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
    # Hesap silindiyse dolu (FR-06). Satır silinmez, kişisel veriler silinir: ilanlar, mesajlar
    # ve verilen puanlar "deleted user" adıyla kalabilsin. Ayrıntı: services/account_service.py.
    deleted_at: Mapped[datetime | None] = mapped_column(UtcDateTime, default=None)

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None
