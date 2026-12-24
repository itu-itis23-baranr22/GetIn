"""Kullanıcının başka kaynakların içindeki kısa görünümü (UserSummary). Güven puanı ve "Often
cancels" rozeti her yerde aynı biçimde gösterilir: profil, katılım isteği, ilan (FR-54.1)."""

from sqlalchemy.orm import object_session

from app.models.user import User
from app.schemas.listing import UserSummary
from app.schemas.user import VerifiedStudentBadge
from app.services import photo_service, trust_service


def user_summary(user: User) -> UserSummary:
    return UserSummary(
        id=user.id,
        display_name=user.display_name,
        photo_url=photo_service.photo_url(user),
        verified_student=VerifiedStudentBadge.of(user),
        trust=trust_service.trust_of(object_session(user), user),
    )
