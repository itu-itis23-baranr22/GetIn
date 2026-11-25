"""Kullanıcı uç noktaları. Şimdilik yalnızca `GET /users/me` (#24); düzenleme WBS-4.2'de."""

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.models.user import User
from app.schemas.user import CurrentUser

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=CurrentUser)
def get_me(user: User = Depends(get_current_user)) -> CurrentUser:
    return CurrentUser.from_user(user)
