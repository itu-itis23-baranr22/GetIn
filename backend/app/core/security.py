"""Şifre hash'leme (bcrypt, NFR-01) ve erişim token'ları (JWT, NFR-03)."""

import hashlib
import hmac
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache

import bcrypt
import jwt

from app.core import clock
from app.core.config import get_settings

JWT_ALGORITHM = "HS256"
# bcrypt yalnızca ilk 72 byte'ı kullanır; daha uzun şifreler kayıtta reddedilir.
MAX_PASSWORD_BYTES = 72


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=get_settings().bcrypt_rounds)
    return bcrypt.hashpw(password.encode(), salt).decode()


def verify_password(password: str, password_hash: str) -> bool:
    encoded = password.encode()
    if len(encoded) > MAX_PASSWORD_BYTES:
        return False
    return bcrypt.checkpw(encoded, password_hash.encode())


def password_hash_needs_update(password_hash: str) -> bool:
    """Hash ayardaki bcrypt maliyetinden farklı bir maliyetle mi üretilmiş (`$2b$12$...`)?"""
    parts = password_hash.split("$")
    if len(parts) < 4 or not parts[2].isdigit():
        return False
    return int(parts[2]) != get_settings().bcrypt_rounds


@lru_cache
def _dummy_hash(rounds: int) -> str:
    return bcrypt.hashpw(b"timing-equaliser", bcrypt.gensalt(rounds=rounds)).decode()


def spend_password_check_time(password: str) -> None:
    """Kayıtlı olmayan adreste de bir bcrypt kontrolü yapar; yanıt süresi adresi ele vermez."""
    verify_password(password, _dummy_hash(get_settings().bcrypt_rounds))


@dataclass(frozen=True)
class AccessToken:
    token: str
    jti: uuid.UUID
    expires_at: datetime


@dataclass(frozen=True)
class TokenClaims:
    user_id: uuid.UUID
    jti: uuid.UUID
    expires_at: datetime
    # Şifre sıfırlanınca bu andan önce verilen token'lar geçersiz olur (FR-05).
    issued_at: datetime


def create_access_token(user_id: uuid.UUID) -> AccessToken:
    settings = get_settings()
    issued_at = clock.now()
    expires_at = issued_at + timedelta(hours=settings.access_token_ttl_hours)
    jti = uuid.uuid4()
    payload = {
        "sub": str(user_id),
        "jti": str(jti),
        "iat": int(issued_at.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm=JWT_ALGORITHM)
    return AccessToken(token=token, jti=jti, expires_at=expires_at)


def decode_access_token(token: str) -> TokenClaims | None:
    """İmzası geçerli ve süresi dolmamış token'ın bilgilerini döner; aksi halde None.

    Süre kontrolü PyJWT yerine `clock.now()` ile yapılır ki testler zamanı ileri alabilsin.
    """
    try:
        payload = jwt.decode(
            token,
            get_settings().jwt_secret,
            algorithms=[JWT_ALGORITHM],
            options={
                "require": ["sub", "jti", "iat", "exp"],
                "verify_exp": False,
                "verify_iat": False,
            },
        )
        claims = TokenClaims(
            user_id=uuid.UUID(payload["sub"]),
            jti=uuid.UUID(payload["jti"]),
            expires_at=datetime.fromtimestamp(payload["exp"], UTC),
            issued_at=datetime.fromtimestamp(payload["iat"], UTC),
        )
    except (jwt.InvalidTokenError, ValueError, TypeError):
        return None
    if claims.expires_at <= clock.now():
        return None
    return claims


# ───────── e-posta linkleri ve adres hash'leri (#29) ─────────


def new_link_token() -> tuple[str, str]:
    """E-posta linkine konacak rastgele token ve veritabanında saklanacak SHA-256 hash'i.

    Token'ın kendisi hiçbir yerde saklanmaz; veritabanı sızsa da linkler kullanılamaz.
    """
    token = secrets.token_urlsafe(32)
    return token, hash_link_token(token)


def hash_link_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def email_fingerprint(normalized_email: str) -> str:
    """Adresin anahtarlı hash'i (HMAC-SHA256, FR-56).

    Yasaklı adresler ve doğrulanmış okul adresleri bu değerle saklanır: aynı adres tekrar
    kullanıldığında tanınır ama adresin kendisi saklanmaz. Anahtar (EMAIL_HASH_KEY) olmadan
    bilinen adreslerden tahmin edilemez.
    """
    key = get_settings().email_hash_key.encode()
    return hmac.new(key, normalized_email.encode(), hashlib.sha256).hexdigest()
