"""Oturum kayıtları: çıkış yapılmış token'lar (NFR-03) ve giriş denemeleri (FR-02)."""

import uuid
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, Integer, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core import clock
from app.models.base import Base
from app.models.types import UtcDateTime


class RevokedToken(Base):
    """Çıkışta geçersiz kılınan token'ların `jti` listesi (denylist)."""

    __tablename__ = "revoked_tokens"

    jti: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE", name="fk_revoked_tokens_user_id")
    )
    # Bu zamandan sonra token zaten geçersizdir; satır temizlenebilir.
    expires_at: Mapped[datetime] = mapped_column(UtcDateTime, index=True)
    revoked_at: Mapped[datetime] = mapped_column(
        UtcDateTime, default=lambda: clock.now(), server_default=func.now()
    )


class LoginAttempt(Base):
    """Her giriş denemesi; kayıtlı olmayan adresler de sayılır (FR-02)."""

    __tablename__ = "login_attempts"
    __table_args__ = (Index("ix_login_attempts_email_attempted_at", "email", "attempted_at"),)

    # SQLite yalnızca INTEGER PRIMARY KEY'i otomatik artırır (testler).
    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True
    )
    email: Mapped[str] = mapped_column(String(254))
    succeeded: Mapped[bool] = mapped_column(Boolean)
    attempted_at: Mapped[datetime] = mapped_column(UtcDateTime)
