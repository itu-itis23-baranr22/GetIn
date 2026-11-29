"""Profil düzenleme ve herkese açık profil (US-04, US-05; FR-04, FR-44, FR-45, FR-53).

Bio'nun moderasyon durumu (`bio_status`):
- Yeni ya da değişen bio denetlenir; işaretlenirse `under_review` olur, diğer kullanıcılardan
  gizlenir ve yazara bildirim gider (FR-44, FR-45).
- İncelemedeki bio düzenlense de incelemede kalır (ilanlardaki gibi); yalnızca moderatör
  kararıyla çıkar (bkz. services/moderation_admin.py). Kuyruk her zaman güncel metni gösterir.
- Bio tamamen silinirse (null) incelenecek bir şey kalmaz: durum `visible` olur ve açık kuyruk
  kaydı kapanır.
- Moderatörün kaldırdığı bio silinir ve durum `removed` olur; yazar yeni bir bio yazabilir, o da
  aynı denetimden geçer.
"""

import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import ApiError, validation_failed
from app.models.category import Category
from app.models.moderation import ModerationCaseRecord
from app.models.notification import NotificationType
from app.models.user import BioStatus, User, UserInterest
from app.moderation import ContentRef, ContentType, ModerationService
from app.repositories import listings as listings_repo
from app.repositories import users
from app.schemas.user import InterestInput, UpdateProfileRequest
from app.services import notification_service as notices

BIO_DELETED_REASON = "The author deleted their bio."
ACCOUNT_DELETED_REASON = "The author deleted their account."


def update_profile(
    db: Session, user: User, data: UpdateProfileRequest, moderation: ModerationService
) -> User:
    """Yalnızca istekte gönderilen alanları değiştirir.

    Önce her şey denetlenir (bilinmeyen kategori, bio moderasyonu), sonra kaydedilir: 422 alan
    bir istekten hiçbir alan kaydedilmez. İşaretlenen bio aynı işlemde kuyruğa yazılır (#51).
    """
    # displayName ve interests için null'ı şema reddeder; None "gönderilmedi" demektir.
    # photoUrl ve bio null ile silinebildiği için onlarda model_fields_set'e bakılır.
    sent = data.model_fields_set

    known: dict[uuid.UUID, Category] = {}
    if data.interests is not None:
        known = _known_categories(db, data.interests)

    new_bio_status = None
    if "bio" in sent and data.bio != user.bio:
        new_bio_status = _check_bio(user, data.bio, moderation)

    if data.display_name is not None:
        user.display_name = data.display_name
    if "photo_url" in sent:
        user.photo_url = str(data.photo_url) if data.photo_url is not None else None
    if new_bio_status is not None:
        _set_bio(db, user, data.bio, new_bio_status)
    if data.interests is not None:
        _replace_interests(user, data.interests, known)

    db.commit()
    return user


def get_public_profile(db: Session, user_id: uuid.UUID) -> User:
    """Silinmiş hesap (US-06) var olmayan hesap gibi 404 döner: satır yalnızca eski ilan ve
    mesajlarda "Deleted user" adı kalsın diye tutulur, profili yoktur."""
    user = users.get_by_id(db, user_id)
    if user is None or user.is_deleted:
        raise ApiError(404, "NOT_FOUND", "Not found", "This user does not exist.")
    return user


def close_bio_cases(db: Session, user_id: uuid.UUID, reason: str, now: datetime) -> None:
    """Bio silindiğinde (yazar ya da hesap silme) açık bio kayıtları kuyruktan çıkar. Bu bir
    moderatör kararı değildir: `decision` ve `decided_by_id` boş kalır. Commit çağırana aittir."""
    cases = db.scalars(
        select(ModerationCaseRecord).where(
            ModerationCaseRecord.content_type == ContentType.BIO.value,
            ModerationCaseRecord.content_id == user_id,
            ModerationCaseRecord.status == "open",
        )
    ).all()
    for case in cases:
        case.status = "resolved"
        case.decision_reason = reason
        case.decided_at = now


def _known_categories(db: Session, interests: list[InterestInput]) -> dict[uuid.UUID, Category]:
    known = listings_repo.get_categories(db, (interest.category_id for interest in interests))
    for index, interest in enumerate(interests):
        if interest.category_id not in known:
            raise validation_failed(f"interests.{index}.categoryId", "Unknown category.")
    return known


def _check_bio(user: User, bio: str | None, moderation: ModerationService) -> BioStatus:
    """Yeni ya da değişen bio moderasyondan geçer (FR-44); işaretlenirse incelemeye alınır ve
    moderatör karar verene kadar diğer kullanıcılardan gizlenir (FR-45, UC-02 E2). İncelemedeki
    bio değişse de incelemede kalır."""
    if bio is None:
        return BioStatus.VISIBLE
    # Yapay zekâ servisine yalnızca bio metni gider (NFR-05.3); kimlik sadece kuyruk kaydında.
    result = moderation.check(
        ContentRef(ContentType.BIO, str(user.id), bio, is_edit=user.bio is not None)
    )
    if result.under_review or user.bio_status is BioStatus.UNDER_REVIEW:
        return BioStatus.UNDER_REVIEW
    return BioStatus.VISIBLE


def _set_bio(db: Session, user: User, bio: str | None, status: BioStatus) -> None:
    if status is BioStatus.UNDER_REVIEW and user.bio_status is not BioStatus.UNDER_REVIEW:
        # FR-45.1, FR-27.3: incelemeye alındığı anda (visible ya da removed'dan); incelemedeyken
        # yapılan düzenlemeler yeni bildirim doğurmaz.
        notices.notify(
            db,
            user.id,
            NotificationType.CONTENT_UNDER_REVIEW,
            "Bio'n incelemede",
            "Profilindeki bio bir moderatör inceleyene kadar diğer kullanıcılara gösterilmiyor.",
        )
    if bio is None and user.bio_status is BioStatus.UNDER_REVIEW:
        close_bio_cases(db, user.id, BIO_DELETED_REASON, clock.now())
    user.bio = bio
    user.bio_status = status


def _replace_interests(
    user: User, interests: list[InterestInput], known: dict[uuid.UUID, Category]
) -> None:
    """Listeyi isteğin listesiyle değiştirir. Var olan satırlar yerinde güncellenir: aynı
    (user_id, category_id) için silip yeniden eklemek birincil anahtar çakışması doğurur."""
    current = {interest.category_id: interest for interest in user.interests}
    wanted = {interest.category_id: interest.experience_level for interest in interests}

    for category_id, interest in current.items():
        if category_id not in wanted:
            user.interests.remove(interest)
    for category_id, level in wanted.items():
        if category_id in current:
            current[category_id].experience_level = level
        else:
            user.interests.append(UserInterest(category=known[category_id], experience_level=level))
