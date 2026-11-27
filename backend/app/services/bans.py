"""Yasaklı adresler (FR-56, US-44).

Banlama işleminin kendisi moderasyon API'siyle (#51) gelecek; o, kullanıcıyı banlarken
`ban_addresses()`'i çağırır. Kayıt ve okul e-postası doğrulaması `is_email_banned()` ile
yasaklı adresleri reddeder.
"""

from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import ApiError
from app.core.security import email_fingerprint
from app.models.user import User
from app.repositories import verification as repo


def email_banned_error() -> ApiError:
    return ApiError(
        409,
        "EMAIL_BANNED",
        "Email address cannot be used",
        "This email address belongs to a banned account and cannot be used again.",
    )


def is_email_banned(db: Session, normalized_email: str) -> bool:
    return repo.is_banned(db, email_fingerprint(normalized_email))


def ban_addresses(db: Session, user: User) -> None:
    """Kullanıcının kayıt adresini ve doğrulanmış okul adresini yasaklı listesine ekler.

    Kayıtlar kullanıcıya bağlı değildir; hesap silinse de kalır (US-44-S4). Commit çağırana aittir.
    """
    now = clock.now()
    repo.add_banned(db, email_fingerprint(user.email), now)
    if user.student_email_hash is not None:
        repo.add_banned(db, user.student_email_hash, now)
