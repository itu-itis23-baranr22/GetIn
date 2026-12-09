"""Anahtar kelime yedeğiyle yayınlanan içeriğin AI ile yeniden kontrolü (#112).

PO decision, 9 Dec 2026: önce yayınla, sonra yeniden kontrol et. Gemini erişilemezken (zaman
aşımı, 429, 5xx, geçersiz yanıt veya anahtar yok) anahtar kelime listesiyle "safe" olarak
yayınlanan ilan, pano mesajı ve biyografiler `pending_moderation_checks` tablosunda tutulur.

`jobs.run_once` her turda `recheck_pending` çağırır:
- Bekleyen en fazla `BATCH_SIZE` (50) kayıt en eskiden yeniye alınır.
- Silinmiş ya da moderatörce kaldırılmış içerik Gemini'ye gönderilmeden atlanır ve kaydı silinir.
- Güncel metin Gemini'ye gönderilir; yalnızca metin gider (NFR-05.3).
- Sınıflandırıcı yanıt verirken içerik düzenlendiyse bekleme kaydı silinmez, yeni metin sonraki
  turda kontrol edilir.
- İşaretlenen içerik doğrudan işaretlemeyle aynı yoldan geçer: görünürlük (FR-45), `gemini_recheck`
  kaynaklı moderasyon kaydı ve yazara bildirim.
- Servis hata verirse tur durur ve aynı `Backoff` (`services/listing_embeddings.Backoff`) ile geri
  çekilir; HTTP 429'da on kat uzun bekler. Loglarda yalnızca kimlik ve sayı vardır (NFR-05).
"""

import logging
import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.listing import Listing, ListingStatus, ModerationStatus
from app.models.message import BoardMessage
from app.models.moderation import PendingModerationCheck
from app.models.user import BioStatus, User
from app.moderation import (
    CheckSource,
    ClassifierUnavailable,
    ContentType,
    ModerationCategory,
    TextClassifier,
    fallback_check_count,
)
from app.moderation.guard import looks_like_manipulation
from app.services import board_service, listing_service, profile_service
from app.services.listing_embeddings import Backoff
from app.services.moderation_store import DbModerationQueue

log = logging.getLogger(__name__)

BATCH_SIZE = 50


def _load_target(
    db: Session, content_type: ContentType, content_id: uuid.UUID
) -> tuple[object | None, str | None]:
    """İçerik nesnesini ve güncel metnini döner; silinmiş veya kaldırılmışsa `(None, None)`."""
    if content_type is ContentType.LISTING:
        listing = db.get(Listing, content_id)
        if (
            listing is None
            or listing.moderation_status is ModerationStatus.REMOVED
            or listing.status is ListingStatus.DRAFT
        ):
            return None, None
        text = listing_service.moderation_text(listing)
        return (listing, text) if text.strip() else (None, None)

    if content_type is ContentType.MESSAGE:
        message = db.get(BoardMessage, content_id)
        if (
            message is None
            or message.deleted_at is not None
            or message.moderation_status == "removed"
        ):
            return None, None
        listing = db.get(Listing, message.listing_id)
        if listing is None:
            return None, None
        return ((listing, message), message.body) if message.body.strip() else (None, None)

    user = db.get(User, content_id)
    if (
        user is None
        or user.is_deleted
        or user.bio is None
        or not user.bio.strip()
        or user.bio_status is BioStatus.REMOVED
    ):
        return None, None
    return user, user.bio


def _apply_flag(
    db: Session,
    content_type: ContentType,
    content_id: uuid.UUID,
    target: object,
    category: ModerationCategory,
    now: datetime,
) -> None:
    """Doğrudan işaretlemeyle aynı yol: görünürlük (FR-45), case (`gemini_recheck`), bildirim."""
    case = DbModerationQueue(db).flag(
        content_type, str(content_id), category, CheckSource.GEMINI_RECHECK
    )
    if content_type is ContentType.LISTING:
        assert isinstance(target, Listing)
        listing_service.mark_under_review(db, target, now)
    elif content_type is ContentType.MESSAGE:
        listing, message = target
        assert isinstance(listing, Listing) and isinstance(message, BoardMessage)
        board_service.mark_under_review(db, listing, message, now)
    else:
        assert isinstance(target, User)
        profile_service.mark_bio_under_review(db, target)
    log.info(
        "content flagged: %s %s as %s by %s (case %s)",
        content_type.value,
        content_id,
        category.value,
        CheckSource.GEMINI_RECHECK.value,
        case.case_id,
    )


def _pending_count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(PendingModerationCheck)) or 0


def recheck_pending(
    db: Session,
    classifier: TextClassifier | None,
    now: datetime,
    backoff: Backoff | None = None,
    *,
    limit: int = BATCH_SIZE,
) -> int:
    """Bekleyen içeriklerden en fazla `limit` tanesini Gemini ile yeniden kontrol eder.

    Sınıflandırıcıya gönderilen (silinmemiş, yanıt alınmış) içerik sayısını döner.
    `classifier` yoksa (API anahtarı ayarlanmamış) adım atlanır.
    """
    if classifier is None:
        return 0
    if backoff is not None and not backoff.should_run():
        return 0

    keys = list(
        db.execute(
            select(PendingModerationCheck.content_type, PendingModerationCheck.content_id)
            .order_by(
                PendingModerationCheck.created_at,
                PendingModerationCheck.content_type,
                PendingModerationCheck.content_id,
            )
            .limit(limit)
        ).all()
    )
    if not keys:
        return 0

    checked = 0
    flagged = 0
    skipped = 0

    for content_type_str, content_id in keys:
        content_type = ContentType(content_type_str)
        _, text = _load_target(db, content_type, content_id)
        if text is None:
            pending_row = db.get(PendingModerationCheck, (content_type_str, content_id))
            if pending_row is not None:
                db.delete(pending_row)
                db.commit()
            skipped += 1
            continue

        try:
            category = classifier.classify(text)
        except ClassifierUnavailable as exc:
            db.rollback()
            remaining = _pending_count(db)
            if backoff is None:
                log.warning(
                    "moderation recheck unavailable (pending=%d); retrying on the next run",
                    remaining,
                )
            else:
                backoff.failed(quota_exceeded=exc.status == 429)
                log.warning(
                    "moderation recheck unavailable (%d failures in a row%s, pending=%d); "
                    "skipping the next %d runs",
                    backoff.failures,
                    ", quota exceeded" if exc.status == 429 else "",
                    remaining,
                    backoff.runs_to_skip,
                )
            break

        if backoff is not None:
            backoff.succeeded()

        if looks_like_manipulation(text):
            log.warning("possible manipulation attempt: %s %s", content_type.value, content_id)

        # Ağ çağrısı sürerken içerik düzenlenmiş, silinmiş ya da başka bir istekle kontrol
        # edilmiş olabilir: tazeleyip metni yeniden doğrula.
        db.expire_all()
        pending_row = db.get(PendingModerationCheck, (content_type_str, content_id))
        if pending_row is None:
            continue
        target, current_text = _load_target(db, content_type, content_id)
        if current_text is None or target is None:
            db.delete(pending_row)
            db.commit()
            skipped += 1
            continue
        if current_text != text:
            # İçerik kontrol sürerken değişti; yeni metnin sonraki turda kontrol edilmesi için
            # bekleme kaydını koru.
            continue

        if category is not ModerationCategory.SAFE:
            _apply_flag(db, content_type, content_id, target, category, now)
            flagged += 1
        db.delete(pending_row)
        db.commit()
        checked += 1

    if checked or skipped:
        log.info(
            "moderation recheck finished: checked=%d flagged=%d skipped=%d pending=%d "
            "fallback_total=%d",
            checked,
            flagged,
            skipped,
            _pending_count(db),
            fallback_check_count(),
        )
    return checked
