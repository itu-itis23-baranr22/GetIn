"""Çıkış yapılmış token'lar ve giriş denemeleri."""

import uuid
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models.auth import LoginAttempt, RevokedToken


def revoke_token(db: Session, jti: uuid.UUID, user_id: uuid.UUID, expires_at: datetime) -> None:
    if db.get(RevokedToken, jti) is None:
        db.add(RevokedToken(jti=jti, user_id=user_id, expires_at=expires_at))


def is_token_revoked(db: Session, jti: uuid.UUID) -> bool:
    return db.get(RevokedToken, jti) is not None


def add_login_attempt(db: Session, email: str, succeeded: bool, attempted_at: datetime) -> None:
    db.add(LoginAttempt(email=email, succeeded=succeeded, attempted_at=attempted_at))


def failed_attempts_since(db: Session, email: str, since: datetime) -> list[datetime]:
    """`since`'ten sonraki ve son başarılı girişten sonraki hatalı denemelerin zamanları (eskiden
    yeniye)."""
    last_success = db.scalar(
        select(func.max(LoginAttempt.attempted_at)).where(
            LoginAttempt.email == email,
            LoginAttempt.succeeded.is_(True),
            LoginAttempt.attempted_at > since,
        )
    )
    query = select(LoginAttempt.attempted_at).where(
        LoginAttempt.email == email,
        LoginAttempt.succeeded.is_(False),
        LoginAttempt.attempted_at > since,
    )
    if last_success is not None:
        query = query.where(LoginAttempt.attempted_at > last_success)
    return list(db.scalars(query.order_by(LoginAttempt.attempted_at, LoginAttempt.id)))


def delete_login_attempts(db: Session, email: str) -> None:
    """Adrese ait giriş denemelerini siler (hesap silme, FR-06.1)."""
    db.execute(delete(LoginAttempt).where(LoginAttempt.email == email))
