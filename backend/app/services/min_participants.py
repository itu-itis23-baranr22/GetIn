"""En az katılımcı sayısı ve otomatik iptal (#171).

Organizatör isteğe bağlı bir en az katılımcı sayısı verebilir (`listings.min_participants`).
Sayılan kişiler kapasitedekiyle aynıdır: organizatör + onaylı katılımcılar; bekleyen istekler,
bekleme listesi ve teklifler sayılmaz.

Arka plan görevi (services/jobs.py) her turda `process_due` çağırır:
- Başlangıca 3 saat kala sayıya ulaşılmadıysa ilan sistem tarafından iptal edilir
  ("Not enough participants"). Organizatör, onaylılar, bekleyenler, bekleme listesi ve teklif
  alanlar bildirim alır. Organizatöre geç iptal cezası yazılmaz (FR-37.2) ve "Often cancels"
  rozetine sayılmaz (FR-54): ikisi de `late_cancellation`'a bakar.
- Başlangıca 24 saat kala hâlâ ulaşılmadıysa organizatöre bir kez uyarı gider. İlan başlangıçtan
  24 saatten az önce açıldıysa uyarı yoktur.

İlan satırı kilitlenerek işlenir; iki tur (ya da iki API örneği) aynı anda çalışsa da ilan bir
kez iptal edilir, uyarının tekrarını `dedup_key` önler. Başlangıç saati geçmiş ilana dokunulmaz:
Render örneği bu arada uyuduysa etkinlik iptal edilmeden başlar.

Kurallar (`check_update` / `check_create`): en az 2, en fazla kapasite; başlangıca 3 saatten az
kala konamaz ve değiştirilemez; biri katıldıktan sonra yükseltilemez (düşürülebilir).
"""

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import field_error
from app.models.listing import Listing, ListingStatus, ModerationStatus
from app.services import listing_service, participation_service
from app.services import notification_service as notices

CANCEL_BEFORE = timedelta(hours=3)
WARN_BEFORE = timedelta(hours=24)
REASON = "Not enough participants"
FIELD = "minParticipants"


def participant_count(listing: Listing) -> int:
    """Organizatör + onaylı katılımcılar (kapasiteyle aynı sayım, FR-24)."""
    return 1 + participation_service.approved_count(listing)


# ───────── doğrulama ─────────


def _too_late() -> Exception:
    return field_error(
        FIELD,
        "min_participants_too_late",
        "The minimum number of participants cannot be set or changed less than 3 hours "
        "before the start.",
    )


def _above_capacity(field: str = FIELD) -> Exception:
    return field_error(
        field,
        "min_participants_above_capacity",
        "The minimum number of participants cannot be higher than the capacity.",
    )


def check_create(minimum: int | None, capacity: int, start_time: datetime, now: datetime) -> None:
    if minimum is None:
        return
    if minimum > capacity:
        raise _above_capacity()
    if start_time - now < CANCEL_BEFORE:
        raise _too_late()


def check_update(
    listing: Listing,
    *,
    minimum_sent: bool,
    minimum: int | None,
    capacity: int,
    start_time: datetime,
    now: datetime,
) -> None:
    """`minimum`, `capacity` ve `start_time` düzenlemeden sonraki değerlerdir. İlan satırı
    kilitliyken çağrılır: onaylı katılımcı sayısı güncel olmalı."""
    if minimum is not None and minimum > capacity:
        raise _above_capacity(FIELD if minimum_sent else "capacity")
    if not minimum_sent or minimum == listing.min_participants:
        return
    if min(listing.start_time, start_time) - now < CANCEL_BEFORE:
        raise _too_late()
    raised = (minimum or 0) > (listing.min_participants or 0)
    if raised and participation_service.approved_count(listing) > 0:
        raise field_error(
            FIELD,
            "min_participants_raised",
            "The minimum number of participants cannot be raised after someone has joined. "
            "You can still lower it.",
        )


# ───────── arka plan görevi ─────────


def process_due(db: Session, now: datetime) -> int:
    """Başlangıcına 24 saatten az kalmış, en az katılımcı sayısı olan ilanları işler. İptal
    edilen ilan sayısını döner."""
    due = db.scalars(
        select(Listing.id)
        .where(
            Listing.min_participants.is_not(None),
            Listing.status.in_([ListingStatus.OPEN, ListingStatus.FULL]),
            Listing.moderation_status != ModerationStatus.REMOVED,
            Listing.start_time > now,
            Listing.start_time <= now + WARN_BEFORE,
        )
        .order_by(Listing.start_time)
    ).all()
    cancelled = 0
    for listing_id in due:
        listing = participation_service.lock_listing(db, listing_id)
        if listing is None or not _still_due(listing, now):
            db.rollback()
            continue
        # Süresi dolan teklifler ve askıdaki katılımcılar önce düşsün: sayım güncel olsun.
        participation_service.refresh(listing, now)
        count = participant_count(listing)
        if count < listing.min_participants:
            if listing.start_time - now <= CANCEL_BEFORE:
                _cancel(db, listing, now, count)
                cancelled += 1
            elif listing.created_at <= listing.start_time - WARN_BEFORE:
                notices.participants_needed(db, listing, count)
        db.commit()
    return cancelled


def _still_due(listing: Listing, now: datetime) -> bool:
    return (
        listing.min_participants is not None
        and listing.status in (ListingStatus.OPEN, ListingStatus.FULL)
        and listing.moderation_status is not ModerationStatus.REMOVED
        and now < listing.start_time <= now + WARN_BEFORE
    )


def _cancel(db: Session, listing: Listing, now: datetime, count: int) -> None:
    listing_service.cancel_without_check(db, listing, now, REASON, too_few=count)
    listing.cancelled_by_system = True
    listing.late_cancellation = False  # FR-37.2: sistem iptali cezasızdır
