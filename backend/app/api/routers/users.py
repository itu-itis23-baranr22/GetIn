"""Kullanıcı uç noktaları: kendi profilim ve okul e-postası doğrulama (#24, #29).

Profil düzenleme WBS-4.2'de (#25) gelecek.
"""

from fastapi import APIRouter, BackgroundTasks, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_email_sender
from app.core.database import get_db
from app.models.user import User
from app.schemas.user import CurrentUser, StudentVerificationPending
from app.schemas.verification import StudentVerificationRequest
from app.services import verification_service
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
