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
from sqlalchemy.orm.attributes import flag_modified

from app.core import clock
from app.core.errors import ApiError, unauthenticated, validation_failed
from app.models.category import Category
from app.models.moderation import ModerationCaseRecord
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

    Moderasyon (yapay zekâ çağrısı saniyeler sürebilir) kilitsiz yapılır; alanlar yazılmadan önce
    kullanıcı satırı kilitlenip tazelenir. Böylece arada gelen istekler (aynı kullanıcının başka
    bir PATCH'i, hesap silme, moderatör kararı) ezilmez ve kararlar güncel değerle verilir.
    """
    # displayName ve interests için null'ı şema reddeder; None "gönderilmedi" demektir.
    # photoUrl ve bio null ile silinebildiği için onlarda model_fields_set'e bakılır.
    sent = data.model_fields_set

    known: dict[uuid.UUID, Category] = {}
    if data.interests is not None:
        known = _known_categories(db, data.interests)

    # Bio yalnızca bu istekte denetlendiyse yazılır: denetlenmemiş bir metin hiç kaydedilmez.
    # Yapay zekâ çağrısı kilitsiz yapılır; vaka ve bekleyen yeniden kontrol kayıtları kullanıcı
    # satırı kilitlendikten sonra yazılır (kilit sırası: users → pending_moderation_checks).
    bio_changed = "bio" in sent and data.bio != user.bio
    bio_ref: ContentRef | None = None
    bio_decision = None
    if bio_changed and data.bio is not None:
        bio_ref = ContentRef(ContentType.BIO, str(user.id), data.bio, is_edit=user.bio is not None)
        bio_decision = moderation.classify(bio_ref)

    # `key_share`: PostgreSQL'de FOR NO KEY UPDATE. Aynı kilidi alan hesap silme, başka bir
    # PATCH ve moderasyon yeniden kontrolü bekler; bu kullanıcıya bildirim yazan işlemlerin
    # yabancı anahtar kontrolü (FOR KEY SHARE) beklemez. `key_share` olmadan (FOR UPDATE) onları
    # da bekletir: ilanı kilitleyip bildirim yazan bir işlemle hesap silme ters sırada kilitlenip
    # deadlock olur (#83 review).
    # `of`: verified_university outer join ile yüklendiği için PostgreSQL `of` olmadan kilidi
    # reddeder. refresh ilgi alanlarını da yeniden yükler.
    db.refresh(user, with_for_update={"of": User, "key_share": True})
    # FR-06.1: moderasyonu beklerken silinen hesaba kişisel veri geri yazılmaz.
    if user.is_deleted:
        raise unauthenticated()

    bio_flagged = False
    if bio_ref is not None and bio_decision is not None:
        bio_flagged = moderation.record(bio_ref, bio_decision).under_review

    if data.display_name is not None:
        user.display_name = data.display_name
    if "photo_url" in sent:
        user.photo_url = str(data.photo_url) if data.photo_url is not None else None
        # #167: adres (veya null) gönderen kullanıcı yüklenmiş fotoğrafını değiştirmiş olur;
        # aksi hâlde yüklenmiş fotoğraf adresin önüne geçerdi.
        user.photo = None
    if bio_changed:
        _set_bio(db, user, data.bio, flagged=bio_flagged)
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


def mark_bio_under_review(db: Session, user: User) -> None:
    """FR-45: işaretlenen bio'yu incelemeye alır ve yazara bildirim gönderir."""
    if user.bio_status is not BioStatus.UNDER_REVIEW:
        notices.bio_under_review(db, user.id)
    user.bio_status = BioStatus.UNDER_REVIEW
    flag_modified(user, "bio_status")


def _set_bio(db: Session, user: User, bio: str | None, *, flagged: bool) -> None:
    """`user` kilitli ve tazelenmiş olmalı: yeni durum güncel `bio_status`'a göre verilir.

    İşaretlenen bio incelemeye alınır ve moderatör karar verene kadar diğer kullanıcılardan
    gizlenir (FR-45, UC-02 E2); incelemedeki bio değişse de incelemede kalır.
    """
    if bio is None:
        status = BioStatus.VISIBLE
    elif flagged or user.bio_status is BioStatus.UNDER_REVIEW:
        status = BioStatus.UNDER_REVIEW
    else:
        status = BioStatus.VISIBLE
    if status is BioStatus.UNDER_REVIEW and user.bio_status is not BioStatus.UNDER_REVIEW:
        # FR-45.1, FR-27.3: incelemeye alındığı anda (visible ya da removed'dan); incelemedeyken
        # yapılan düzenlemeler yeni bildirim doğurmaz.
        notices.bio_under_review(db, user.id)
    if bio is None and user.bio_status is BioStatus.UNDER_REVIEW:
        close_bio_cases(db, user.id, BIO_DELETED_REASON, clock.now())
    user.bio = bio
    user.bio_status = status
    # Değer yüklenenle aynı olsa da UPDATE'e girsin: SQLAlchemy değişmeyen sütunu yazmaz, o
    # zaman başka bir işlemin yazdığı durum yeni bio'nun yanında kalırdı (FR-45.1).
    flag_modified(user, "bio_status")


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
