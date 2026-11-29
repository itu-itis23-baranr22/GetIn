"""Kullanıcı uç noktaları: kendi profilim ve profil düzenleme (US-04), herkese açık profil
(US-05), okul e-postası doğrulama (#29) ve hesap silme (US-06)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Path, Response, status
from sqlalchemy.orm import Session

from app.api.deps import (
    CurrentSession,
    get_current_session,
    get_current_user,
    get_email_sender,
    get_moderation_service,
)
from app.core.database import get_db
from app.models.user import User
from app.moderation import ModerationService
from app.schemas.user import (
    CurrentUser,
    DeleteAccountRequest,
    PublicProfile,
    StudentVerificationPending,
    UpdateProfileRequest,
)
from app.schemas.verification import StudentVerificationRequest
from app.services import account_service, profile_service, verification_service
from app.services.email import EmailSender, send_safely

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=CurrentUser)
def get_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> CurrentUser:
    return CurrentUser.from_user(user, pending=verification_service.pending_for(db, user))


@router.patch("/me", response_model=CurrentUser)
def update_me(
    data: UpdateProfileRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    moderation: ModerationService = Depends(get_moderation_service),
) -> CurrentUser:
    """Yalnızca gönderilen alanlar değişir; `interests` listenin tamamını değiştirir. Değişen bio
    moderasyondan geçer; işaretlenirse `bioStatus` `under_review` olur (FR-04, FR-44, FR-45)."""
    user = profile_service.update_profile(db, user, data, moderation)
    return CurrentUser.from_user(user, pending=verification_service.pending_for(db, user))


@router.post(
    "/me/student-verification",
    response_model=StudentVerificationPending,
    status_code=status.HTTP_202_ACCEPTED,
)
def request_student_verification(
    data: StudentVerificationRequest,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    sender: EmailSender = Depends(get_email_sender),
) -> StudentVerificationPending:
    """Tanınan bir üniversite adresine 24 saat geçerli doğrulama linki gönderir (FR-07, FR-56)."""
    request, message = verification_service.request_verification(db, user, data.email)
    background.add_task(send_safely, sender, message)
    return StudentVerificationPending(email=data.email, expires_at=request.expires_at)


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


# /me yollarından sonra kalmalı: önce tanımlanırsa "me" kullanıcı kimliği gibi okunur.
@router.get("/{userId}", response_model=PublicProfile)
def get_public_profile(
    user_id: Annotated[uuid.UUID, Path(alias="userId")],
    _viewer: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PublicProfile:
    """Herkese açık profil; giriş yapmamış ziyaretçiler profil göremez (FR-53). Silinmiş
    hesaplar yok sayılır (404)."""
    return PublicProfile.from_user(profile_service.get_public_profile(db, user_id))
