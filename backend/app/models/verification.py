"""E-posta linkleri ve yasaklı adresler (#29; FR-05, FR-07, FR-56).

Linklerdeki token'ların yalnızca SHA-256 hash'i saklanır (security.new_link_token).
"""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Index, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core import clock
from app.models.base import Base
from app.models.types import UtcDateTime
from app.models.university import University


class StudentVerificationRequest(Base):
    """Okul adresine gönderilen doğrulama linki (FR-07). 24 saat geçerli, tek kullanımlık."""

    __tablename__ = "student_verification_requests"
    __table_args__ = (Index("ix_student_verification_requests_user_id", "user_id"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE", name="fk_student_verification_requests_user_id"),
    )
    university_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "universities.id",
            ondelete="CASCADE",
            name="fk_student_verification_requests_university_id",
        ),
    )
    # Bekleyen isteği kullanıcıya göstermek için (pendingStudentVerification). Doğrulama
    # tamamlanınca veya yeni istek gelince silinir; kalıcı olan yalnızca email_hash'tir.
    email: Mapped[str | None] = mapped_column(String(254))
    email_hash: Mapped[str] = mapped_column(String(64))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(UtcDateTime)
    used_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    created_at: Mapped[datetime] = mapped_column(
        UtcDateTime, default=lambda: clock.now(), server_default=func.now()
    )

    university: Mapped[University] = relationship(lazy="joined")


class PasswordResetToken(Base):
    """Şifre sıfırlama linki (FR-05). 1 saat geçerli, tek kullanımlık."""

    __tablename__ = "password_reset_tokens"
    __table_args__ = (Index("ix_password_reset_tokens_user_id", "user_id"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE", name="fk_password_reset_tokens_user_id")
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(UtcDateTime)
    used_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    created_at: Mapped[datetime] = mapped_column(
        UtcDateTime, default=lambda: clock.now(), server_default=func.now()
    )


class BannedEmail(Base):
    """Yasaklanmış hesabın adresleri (FR-56, US-44).

    Kullanıcıya bağlı değildir; hesap silinse de kalır (US-44-S4). Adres değil, anahtarlı
    hash'i saklanır (security.email_fingerprint).
    """

    __tablename__ = "banned_emails"

    email_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    banned_at: Mapped[datetime] = mapped_column(
        UtcDateTime, default=lambda: clock.now(), server_default=func.now()
    )
