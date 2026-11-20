"""Kayıt, giriş ve çıkış uç noktaları (US-01, US-02)."""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentSession, get_current_session
from app.core.database import get_db
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from app.schemas.user import CurrentUser
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(data: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Hesap oluşturur ve kullanıcıyı giriş yapmış sayar (FR-01, FR-58, NFR-19)."""
    user, token = auth_service.register(db, data)
    return TokenResponse(
        access_token=token.token, expires_at=token.expires_at, user=CurrentUser.from_user(user)
    )


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """15 dakikada 5 hatalı denemeden sonra 429 döner (FR-02)."""
    user, token = auth_service.login(db, data)
    return TokenResponse(
        access_token=token.token, expires_at=token.expires_at, user=CurrentUser.from_user(user)
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    session: CurrentSession = Depends(get_current_session), db: Session = Depends(get_db)
) -> Response:
    """Bu token'ı sunucuda geçersiz kılar; diğer cihazlardaki oturumlar açık kalır (NFR-03)."""
    auth_service.logout(db, session.claims)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
