"""Kimlik ve rol kontrolü bağımlılıkları (FR-03, NFR-02, NFR-03) ve ortak servisler.

Kullanım:
    user: User = Depends(get_current_user)
    dependencies=[Depends(require_role(UserRole.MODERATOR))]
    moderation: ModerationService = Depends(get_moderation_service)
"""

from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import ApiError
from app.core.security import TokenClaims, decode_access_token
from app.models.user import User, UserRole
from app.moderation import ModerationService, build_moderation_service
from app.repositories import auth_records, users

_bearer = HTTPBearer(auto_error=False)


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
    if user is None:
        raise _unauthenticated()
    return CurrentSession(user=user, claims=claims)


def get_current_user(session: CurrentSession = Depends(get_current_session)) -> User:
    return session.user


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
def get_moderation_service() -> ModerationService:
    """İçerik moderasyonu (#36). Süreç boyunca tek servis: bellek içi kuyruk istekler arasında
    korunur. Kuyruğun veritabanına taşınması moderasyon API'sinde (#51); testler bu bağımlılığı
    `dependency_overrides` ile değiştirir."""
    return build_moderation_service()
