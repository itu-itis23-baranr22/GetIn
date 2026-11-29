"""Kimlik ve rol kontrolü bağımlılıkları (FR-03, NFR-02, NFR-03) ve ortak servisler.

Kullanım:
    user: User = Depends(get_current_user)
    dependencies=[Depends(require_role(UserRole.MODERATOR))]
    moderation: ModerationService = Depends(get_moderation_service)
    extractor: ListingExtractor | None = Depends(get_listing_extractor)
"""

from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import ApiError
from app.core.security import TokenClaims, decode_access_token
from app.listing_ai import ListingExtractor, build_extractor
from app.models.user import User, UserRole
from app.moderation import GeminiClassifier, ModerationService, TextClassifier
from app.repositories import auth_records, users
from app.services.email import EmailSender, build_email_sender
from app.services.moderation_store import DbKeywordStore, DbModerationQueue

_bearer = HTTPBearer(auto_error=False)


def _suspended(user: User) -> ApiError:
    """FR-50: askıya alınmış hesabın oturumu kullanılamaz."""
    from app.services.moderation_admin import suspended_error

    return suspended_error(user)


def _unauthenticated() -> ApiError:
    return ApiError(
        401,
        "UNAUTHENTICATED",
        "Sign-in required",
        "Sign in to continue.",
        headers={"WWW-Authenticate": "Bearer"},
    )


@dataclass(frozen=True)
class CurrentSession:
    user: User
    claims: TokenClaims


def get_current_session(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> CurrentSession:
    """Geçerli, süresi dolmamış ve çıkışta iptal edilmemiş token'ın kullanıcısı.

    Kullanıcı ve rolü her istekte veritabanından okunur; rol token'a yazılmaz.
    """
    if credentials is None:
        raise _unauthenticated()
    claims = decode_access_token(credentials.credentials)
    if claims is None or auth_records.is_token_revoked(db, claims.jti):
        raise _unauthenticated()
    user = users.get_by_id(db, claims.user_id)
    # Silinmiş hesabın tüm cihazlardaki token'ları geçersizdir (FR-06.1).
    if user is None or user.is_deleted:
        raise _unauthenticated()
    # Askıya alınmış hesap, açık oturumla gelse de nedenini ve bitişini öğrenir (FR-50).
    if user.banned_at is not None or (
        user.suspended_until is not None and user.suspended_until > clock.now()
    ):
        raise _suspended(user)
    # FR-05: şifre sıfırlanınca önceki oturumlar kapanır.
    if user.sessions_valid_from is not None and claims.issued_at < user.sessions_valid_from:
        raise _unauthenticated()
    return CurrentSession(user=user, claims=claims)


def get_current_user(session: CurrentSession = Depends(get_current_session)) -> User:
    return session.user


def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User | None:
    """Giriş zorunlu olmayan uç noktalar için: token yoksa None, geçersiz token'a yine 401."""
    if credentials is None:
        return None
    return get_current_session(credentials, db).user


@lru_cache
def get_text_classifier() -> TextClassifier | None:
    """Gemini sınıflandırıcısı (uygulama boyunca tek); API anahtarı yoksa None ve yalnızca
    anahtar kelime listesi kullanılır (FR-46). Testler bunu None ile değiştirir."""
    settings = get_settings()
    if not settings.gemini_api_key:
        return None
    return GeminiClassifier(
        api_key=settings.gemini_api_key,
        model=settings.gemini_moderation_model,
        timeout_seconds=settings.moderation_timeout_seconds,
    )


def get_moderation_service(
    db: Session = Depends(get_db),
    classifier: TextClassifier | None = Depends(get_text_classifier),
) -> ModerationService:
    """İstek başına moderasyon servisi: kuyruk ve anahtar kelimeler veritabanında (#51), böylece
    işaretlenen içerik değişiklikle aynı işlemde kuyruğa yazılır."""
    return ModerationService(classifier, DbKeywordStore(db), DbModerationQueue(db))


@lru_cache
def get_listing_extractor() -> ListingExtractor | None:
    """Açıklamadan ilan formu dolduran Gemini çağrısı (#48, uygulama boyunca tek); API anahtarı
    yoksa None ve uç nokta 503 döner (NFR-11). Testler sahtesiyle değiştirir."""
    return build_extractor()


def require_role(*roles: UserRole) -> Callable[..., User]:
    """Yalnızca verilen rollerden birine sahip kullanıcıları geçirir; diğerlerine 403."""
    allowed = frozenset(roles)

    def dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed:
            raise ApiError(
                403, "FORBIDDEN", "Not allowed", "You do not have permission to do this."
            )
        return user

    return dependency


@lru_cache
def get_email_sender() -> EmailSender:
    """E-posta gönderici; testler sahtesiyle değiştirir (#29)."""
    return build_email_sender()
