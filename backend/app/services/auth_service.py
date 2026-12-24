"""Kayıt, giriş ve çıkış (US-01, US-02; FR-01, FR-02, FR-58, NFR-01, NFR-03)."""

import math
from datetime import timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import ApiError
from app.core.security import (
    AccessToken,
    TokenClaims,
    create_access_token,
    hash_password,
    password_hash_needs_update,
    spend_password_check_time,
    verify_password,
)
from app.models.user import User, UserRole
from app.repositories import auth_records, users
from app.schemas.auth import LoginRequest, RegisterRequest
from app.services import bans, moderation_admin

# FR-02: 15 dakika içinde 5 hatalı denemeden sonra 15 dakika kilit.
MAX_FAILED_ATTEMPTS = 5
ATTEMPT_WINDOW = timedelta(minutes=15)


def _email_in_use() -> ApiError:
    return ApiError(
        409,
        "EMAIL_ALREADY_REGISTERED",
        "Email address already registered",
        "This email address is already in use",
    )


def register(db: Session, data: RegisterRequest) -> tuple[User, AccessToken]:
    # US-44 (FR-56): yasaklı hesabın adresi, hesap silinmiş olsa da kullanılamaz.
    if bans.is_email_banned(db, data.email):
        raise bans.email_banned_error()
    if users.get_by_email(db, data.email) is not None:
        raise _email_in_use()

    user = User(
        email=data.email,
        password_hash=hash_password(data.password),
        display_name=data.name,
        role=UserRole.PARTICIPANT,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:  # Aynı adresle eşzamanlı iki kayıt.
        db.rollback()
        raise _email_in_use() from exc
    return user, create_access_token(user.id)


def login(db: Session, data: LoginRequest) -> tuple[User, AccessToken]:
    now = clock.now()

    # Kilitliyken yapılan denemeler kaydedilmez; yoksa kilit hiç bitmezdi.
    failures = auth_records.failed_attempts_since(db, data.email, now - ATTEMPT_WINDOW)
    if len(failures) >= MAX_FAILED_ATTEMPTS:
        # Kilit, en eski sayılan hatalı deneme pencereden çıkınca biter.
        unlocks_at = failures[-MAX_FAILED_ATTEMPTS] + ATTEMPT_WINDOW
        retry_after = max(1, math.ceil((unlocks_at - now).total_seconds()))
        raise ApiError(
            429,
            "TOO_MANY_LOGIN_ATTEMPTS",
            "Too many attempts",
            "Too many attempts, please try again in 15 minutes",
            headers={"Retry-After": str(retry_after)},
        )

    user = users.get_by_email(db, data.email)
    if user is None:
        spend_password_check_time(data.password)
        succeeded = False
    else:
        succeeded = verify_password(data.password, user.password_hash)
        # #163: maliyeti değişmiş hash, şifre elimizdeyken yeni maliyetle yeniden üretilir.
        if succeeded and password_hash_needs_update(user.password_hash):
            user.password_hash = hash_password(data.password)

    auth_records.add_login_attempt(db, data.email, succeeded, now)
    db.commit()

    if not succeeded or user is None:
        raise ApiError(
            401,
            "INVALID_CREDENTIALS",
            "Sign-in failed",
            "Email address or password is wrong",
        )
    # FR-50: askıya alınmış veya banlanmış hesap giriş yapamaz. Şifre doğruysa söylenir.
    if moderation_admin.is_suspended(user, now):
        raise moderation_admin.suspended_error(user)
    return user, create_access_token(user.id)


def logout(db: Session, claims: TokenClaims) -> None:
    auth_records.revoke_token(db, claims.jti, claims.user_id, claims.expires_at)
    db.commit()
