"""Profil düzenleme ve herkese açık profil (US-04, US-05; FR-04, FR-44, FR-45, FR-53)."""

import uuid

from sqlalchemy.orm import Session

from app.core.errors import ApiError, validation_failed
from app.models.category import Category
from app.models.user import BioStatus, User, UserInterest
from app.moderation import ContentRef, ContentType, ModerationService
from app.repositories import listings as listings_repo
from app.repositories import users
from app.schemas.user import InterestInput, UpdateProfileRequest


def update_profile(
    db: Session, user: User, data: UpdateProfileRequest, moderation: ModerationService
) -> User:
    """Yalnızca istekte gönderilen alanları değiştirir.

    Önce her şey denetlenir (bilinmeyen kategori, bio moderasyonu), sonra kaydedilir: 422 alan
    bir istekten hiçbir alan kaydedilmez.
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
        user.bio = data.bio
        user.bio_status = new_bio_status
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


def _known_categories(db: Session, interests: list[InterestInput]) -> dict[uuid.UUID, Category]:
    known = listings_repo.get_categories(db, (interest.category_id for interest in interests))
    for index, interest in enumerate(interests):
        if interest.category_id not in known:
            raise validation_failed(f"interests.{index}.categoryId", "Unknown category.")
    return known


def _check_bio(user: User, bio: str | None, moderation: ModerationService) -> BioStatus:
    """Yeni ya da değişen bio moderasyondan geçer (FR-44); işaretlenirse incelemeye alınır ve
    moderatör karar verene kadar diğer kullanıcılardan gizlenir (FR-45, UC-02 E2).

    Yazar, yanıttaki `bioStatus` ile bilgilendirilir.
    TODO(#42): "içerik incelemede" bildirimi (FR-27.3) bildirim servisiyle gönderilecek.
    """
    if bio is None:
        return BioStatus.VISIBLE
    # Yapay zekâ servisine yalnızca bio metni gider (NFR-05.3); kimlik sadece kuyruk kaydında.
    result = moderation.check(
        ContentRef(ContentType.BIO, str(user.id), bio, is_edit=user.bio is not None)
    )
    return BioStatus.UNDER_REVIEW if result.under_review else BioStatus.VISIBLE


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
