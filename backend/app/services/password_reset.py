"""Şifre sıfırlama (US-32, FR-05): tek kullanımlık, 1 saat geçerli e-posta linki."""

import uuid
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import ApiError
from app.core.security import hash_link_token, hash_password, new_link_token
from app.models.verification import PasswordResetToken
from app.repositories import users
from app.repositories import verification as repo
from app.services.email import EmailSender, password_reset_email, send_safely

RESET_LINK_TTL = timedelta(hours=1)


def request_reset(db: Session, normalized_email: str, sender: EmailSender) -> None:
    """Adres kayıtlıysa link gönderir. Yanıt her durumda aynıdır; adres var mı belli olmaz."""
    user = users.get_by_email(db, normalized_email)
    if user is None:
        return
    now = clock.now()
    repo.delete_open_reset_tokens(db, user.id)  # Yalnızca son link geçerlidir.
    token, token_hash = new_link_token()
    db.add(
        PasswordResetToken(
            id=uuid.uuid4(),
            user_id=user.id,
            token_hash=token_hash,
            expires_at=now + RESET_LINK_TTL,
            created_at=now,
        )
    )
    db.commit()
    send_safely(sender, password_reset_email(user.email, token))


def confirm_reset(db: Session, token: str, new_password: str) -> None:
    """US-32-S1, S2: geçerli link şifreyi bir kez değiştirir; tüm oturumlar kapanır."""
    now = clock.now()
    record = repo.get_reset_token(db, hash_link_token(token))
    if record is None or record.used_at is not None or record.expires_at <= now:
        raise ApiError(
            400,
            "RESET_TOKEN_INVALID",
            "Link invalid",
            "This link has expired or was already used. Request a new one.",
        )
    user = users.get_by_id(db, record.user_id)
    if user is None:
        raise ApiError(400, "RESET_TOKEN_INVALID", "Link invalid", "Request a new link.")

    user.password_hash = hash_password(new_password)
    # Token'ların `iat` değeri saniye hassasiyetinde; bu andan sonra verilenler geçerli kalır.
    user.sessions_valid_from = now.replace(microsecond=0)
    record.used_at = now
    db.commit()
