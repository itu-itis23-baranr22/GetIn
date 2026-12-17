"""Anahtar kelime yedeğiyle yayınlanan içeriğin AI ile yeniden kontrolü (#112).

PO decision, 9 Dec 2026: önce yayınla, sonra yeniden kontrol et. Sınıflandırıcı tanımlı ama o an
erişilemezken (zaman aşımı, 429, 5xx, geçersiz yanıt) anahtar kelime listesiyle "safe" olarak
yayınlanan ilan, pano mesajı ve biyografiler `pending_moderation_checks` tablosunda tutulur.
API anahtarı ayarlı değilse (yalnız anahtar kelime modu) bekleme kaydı eklenmez.

`jobs.run_once` her turda `recheck_pending` çağırır:
- Bekleyen en fazla `BATCH_SIZE` (50) kayıt, `MAX_RUN_SECONDS` (60 sn) toplam süre sınırı içinde
  tek tek işlenir. Her öğe Gemini çağrısından önce `FOR UPDATE SKIP LOCKED` ile alınıp
  `claimed_until = clock.now() + CLAIM_LEASE_SECONDS` (120 sn) yazılarak atomik olarak bu worker'a
  ayrılır; böylece birden fazla worker aynı öğe için fazladan Gemini kotası tüketmez. Servis
  erişilemezse kira hemen serbest bırakılır; worker beklenmedik biçimde durursa süre dolunca başka
  bir worker devralır.
- Silinmiş ya da moderatörce kaldırılmış içerik Gemini'ye gönderilmeden atlanır ve kaydı silinir.
- Güncel metin Gemini'ye gönderilir; yalnızca metin gider (NFR-05.3).
- Karar yazılmadan önce hedef satır (`users`/`listings`/`board_messages` `FOR NO KEY UPDATE`) ve
  ardından bekleyen satır (`FOR UPDATE SKIP LOCKED`) kilitlenir — mevcut kilit sırasıyla
  (`users → clubs → listings → pending_moderation_checks`) uyumlu, deadlock üretmez. Metin çağrı
  sırasında değiştiyse karar uygulanmaz, bu worker'ın kirası bırakılır ve bekleme kaydı sonraki
  tura kalır.
- İşaretlenen içerik doğrudan işaretlemeyle aynı yoldan geçer: işaretleme anının taze `clock.now()`
  zamanı, görünürlük (FR-45), `gemini_recheck` kaynaklı moderasyon kaydı ve yazara bildirim.
- Servis hata verirse tur durur ve aynı `Backoff` (`services/listing_embeddings.Backoff`) ile geri
  çekilir; HTTP 429'da on kat uzun bekler. Loglarda yalnızca kimlik ve sayı vardır (NFR-05).
"""

import logging
import time
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy import func, or_, select, tuple_
from sqlalchemy.orm import Session

from app.core import clock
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
MAX_RUN_SECONDS = 60.0
CLAIM_LEASE_SECONDS = 120.0


def _load_target(
    db: Session, content_type: ContentType, content_id: uuid.UUID, *, lock: bool = False
) -> tuple[object | None, str | None]:
    """İçerik nesnesini ve güncel metnini döner; silinmiş veya kaldırılmışsa `(None, None)`.

    `lock=True` hedef satırı `FOR NO KEY UPDATE OF <table>` ile kilitler (bildirim/katılım
    yabancı anahtar kontrollerini bekletmeden eşzamanlı düzenleme ve yeniden kontrolleri sıraya
    koyar).
    """
    if content_type is ContentType.LISTING:
        if lock:
            listing = db.scalar(
                select(Listing)
                .where(Listing.id == content_id)
                .with_for_update(of=Listing, key_share=True)
            )
        else:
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
        if lock:
            message = db.scalar(
                select(BoardMessage)
                .where(BoardMessage.id == content_id)
                .with_for_update(of=BoardMessage, key_share=True)
            )
        else:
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

    if lock:
        user = db.scalar(
            select(User).where(User.id == content_id).with_for_update(of=User, key_share=True)
        )
    else:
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


def _lock_pending(
    db: Session, content_type_str: str, content_id: uuid.UUID
) -> PendingModerationCheck | None:
    return db.scalar(
        select(PendingModerationCheck)
        .where(
            PendingModerationCheck.content_type == content_type_str,
            PendingModerationCheck.content_id == content_id,
        )
        .with_for_update(skip_locked=True)
    )


def _apply_flag(
    db: Session,
    content_type: ContentType,
    content_id: uuid.UUID,
    target: object,
    category: ModerationCategory,
    flagged_at: datetime,
) -> None:
    """Doğrudan işaretlemeyle aynı yol: görünürlük (FR-45), case (`gemini_recheck`), bildirim."""
    case = DbModerationQueue(db).flag(
        content_type, str(content_id), category, CheckSource.GEMINI_RECHECK
    )
    if content_type is ContentType.LISTING:
        assert isinstance(target, Listing)
        listing_service.mark_under_review(db, target, flagged_at)
    elif content_type is ContentType.MESSAGE:
        listing, message = target
        assert isinstance(listing, Listing) and isinstance(message, BoardMessage)
        board_service.mark_under_review(db, listing, message, flagged_at)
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


def _claim_next(
    db: Session,
    now: datetime,
    lease: timedelta,
    attempted: set[tuple[str, uuid.UUID]],
) -> tuple[str, uuid.UUID, datetime] | None:
    """Sahipsiz (veya kirası dolmuş) en eski bekleyen kaydı bu worker'a atomik olarak ayırır."""
    stmt = select(PendingModerationCheck).where(
        or_(
            PendingModerationCheck.claimed_until.is_(None),
            PendingModerationCheck.claimed_until <= now,
        )
    )
    if attempted:
        stmt = stmt.where(
            tuple_(
                PendingModerationCheck.content_type,
                PendingModerationCheck.content_id,
            ).notin_(attempted)
        )
    row = db.scalar(
        stmt.order_by(
            PendingModerationCheck.created_at,
            PendingModerationCheck.content_type,
            PendingModerationCheck.content_id,
        )
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if row is None:
        db.rollback()
        return None
    claim_until = now + lease
    row.claimed_until = claim_until
    content_type_str, content_id = row.content_type, row.content_id
    db.commit()
    return content_type_str, content_id, claim_until


def _release_claim(
    db: Session, content_type_str: str, content_id: uuid.UUID, claim_until: datetime
) -> None:
    """Bu worker'ın koyduğu kirayı yalnızca hâlâ kendisine aitse serbest bırakır."""
    db.rollback()
    pending_row = _lock_pending(db, content_type_str, content_id)
    if pending_row is not None and pending_row.claimed_until == claim_until:
        pending_row.claimed_until = None
        db.commit()
    else:
        db.rollback()


def _pending_count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(PendingModerationCheck)) or 0


def recheck_pending(
    db: Session,
    classifier: TextClassifier | None,
    now: datetime | None = None,  # noqa: ARG001  (her öğe için taze clock.now() kullanılır)
    backoff: Backoff | None = None,
    *,
    limit: int = BATCH_SIZE,
    max_seconds: float = MAX_RUN_SECONDS,
    claim_lease_seconds: float = CLAIM_LEASE_SECONDS,
    monotonic: Callable[[], float] = time.monotonic,
) -> int:
    """Bekleyen içeriklerden en fazla `limit` tanesini ve en çok `max_seconds` süre içinde
    Gemini ile yeniden kontrol eder.

    Sınıflandırıcıya gönderilen (silinmemiş, karar uygulanan) içerik sayısını döner.
    `classifier` yoksa (API anahtarı ayarlanmamış) adım atlanır.
    """
    if classifier is None:
        return 0
    if backoff is not None and not backoff.should_run():
        return 0

    lease = timedelta(seconds=claim_lease_seconds)
    started = monotonic()
    checked = 0
    flagged = 0
    skipped = 0
    timed_out = False
    attempted: set[tuple[str, uuid.UUID]] = set()

    for _ in range(limit):
        if monotonic() - started >= max_seconds:
            timed_out = True
            break

        claimed = _claim_next(db, clock.now(), lease, attempted)
        if claimed is None:
            break
        content_type_str, content_id, claim_until = claimed
        attempted.add((content_type_str, content_id))

        content_type = ContentType(content_type_str)
        _, text = _load_target(db, content_type, content_id)
        if text is None:
            db.rollback()
            target, current_text = _load_target(db, content_type, content_id, lock=True)
            pending_row = _lock_pending(db, content_type_str, content_id)
            if pending_row is None:
                db.rollback()
                continue
            if current_text is None or target is None:
                db.delete(pending_row)
                db.commit()
                skipped += 1
                continue
            # İlk okumada boştu ama arada geçerli metin yazıldı: kirayı bırak, sonraki turda bak.
            if pending_row.claimed_until == claim_until:
                pending_row.claimed_until = None
                db.commit()
            else:
                db.rollback()
            continue

        try:
            category = classifier.classify(text)
        except ClassifierUnavailable as exc:
            _release_claim(db, content_type_str, content_id, claim_until)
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
        except Exception:
            _release_claim(db, content_type_str, content_id, claim_until)
            raise

        if backoff is not None:
            backoff.succeeded()

        if looks_like_manipulation(text):
            log.warning("possible manipulation attempt: %s %s", content_type.value, content_id)

        # Yeni işlemde önce hedef satırı (FOR NO KEY UPDATE), sonra bekleyen satırı
        # (FOR UPDATE SKIP LOCKED) kilitle: kilit sırası update_listing/update_profile ile aynı.
        db.rollback()
        target, current_text = _load_target(db, content_type, content_id, lock=True)
        pending_row = _lock_pending(db, content_type_str, content_id)
        if pending_row is None:
            db.rollback()
            continue
        if current_text is None or target is None:
            db.delete(pending_row)
            db.commit()
            skipped += 1
            continue
        if current_text != text:
            # İçerik sınıflandırma sürerken değişti; karar verme, kirayı bırakıp yeni metni
            # sonraki tura bırak.
            if pending_row.claimed_until == claim_until:
                pending_row.claimed_until = None
                db.commit()
            else:
                db.rollback()
            continue

        if category is not ModerationCategory.SAFE:
            _apply_flag(db, content_type, content_id, target, category, clock.now())
            flagged += 1
        db.delete(pending_row)
        db.commit()
        checked += 1

    if checked or skipped or timed_out:
        log.info(
            "moderation recheck finished: checked=%d flagged=%d skipped=%d pending=%d "
            "fallback_total=%d%s",
            checked,
            flagged,
            skipped,
            _pending_count(db),
            fallback_check_count(),
            " (time limit reached)" if timed_out else "",
        )
    return checked
