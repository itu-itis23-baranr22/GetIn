"""Kullanıcı uç noktaları: `GET /users/me` (#24) ve hesap silme (US-06). Profil düzenleme
WBS-4.2'de."""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentSession, get_current_session, get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.user import CurrentUser, DeleteAccountRequest
from app.services import account_service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=CurrentUser)
def get_me(user: User = Depends(get_current_user)) -> CurrentUser:
    return CurrentUser.from_user(user)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(
    data: DeleteAccountRequest,
    session: CurrentSession = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> Response:
    """Hesabı şifreyle onaylayarak siler (FR-06). Yanlış şifrede 422; sonrasında hiçbir token
    geçerli değildir ve aynı adresle giriş yapılamaz."""
    account_service.delete_account(db, session.user, data.password, session.claims)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
