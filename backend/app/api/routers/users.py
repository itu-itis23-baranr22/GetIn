"""Kullanıcı uç noktaları: kendi profilim, okul e-postası doğrulama ve hesap silme
(#24, #29, US-06). Profil düzenleme WBS-4.2'de (#25)."""

from fastapi import APIRouter, BackgroundTasks, Depends, Response, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentSession, get_current_session, get_current_user, get_email_sender
from app.core.database import get_db
from app.models.user import User
from app.schemas.user import CurrentUser, DeleteAccountRequest, StudentVerificationPending
from app.schemas.verification import StudentVerificationRequest
from app.services import account_service, verification_service
from app.services.email import EmailSender, send_safely

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=CurrentUser)
def get_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> CurrentUser:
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
