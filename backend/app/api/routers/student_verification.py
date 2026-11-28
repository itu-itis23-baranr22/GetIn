"""Okul e-postası doğrulama linkinin onayı (FR-07, FR-08).

Giriş gerektirmez: link, kullanıcının giriş yapmadığı bir cihazda açılabilir.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.user import VerifiedStudentBadge
from app.schemas.verification import StudentVerification, TokenConfirmRequest
from app.services import verification_service

router = APIRouter(prefix="/student-verification", tags=["users"])


@router.post("/confirm", response_model=StudentVerification)
def confirm_student_verification(
    data: TokenConfirmRequest, db: Session = Depends(get_db)
) -> StudentVerification:
    """Süresi geçmiş veya kullanılmış link 400 VERIFICATION_TOKEN_INVALID döner."""
    user = verification_service.confirm_verification(db, data.token)
    return StudentVerification(
        verified_student=VerifiedStudentBadge.of(user), verified_at=user.verified_at
    )
