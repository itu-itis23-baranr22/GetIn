"""Yoklama, puanlama ve no-show itirazı (WBS-11.1, #49; FR-33, FR-34, FR-57).

Zaman çizelgesi (E = etkinliğin bitişi, başlangıç + süre):

* E: ilan `completed` olur (FR-33.1); organizatöre yoklama hatırlatması gider (FR-27.2).
* E – E+24 sa: organizatör onaylı katılımcıları `attended` veya `no_show` işaretler (FR-33.2).
  No-show işaretlenen kullanıcıya bildirim gider; itiraz edebileceğini ve son tarihi söyler
  (FR-27.3, FR-57.1).
* E+24 sa: yoklama kesinleşir. İşaretlenmeyenler gelmiş sayılır (FR-33.3); puanlama penceresi
  açılır ve katılımcılara bildirim gider (FR-34.1, FR-27.2).
* E+24 sa – E+72 sa: her katılımcı diğer her katılımcıya bir kez 1-5 yıldız verir (FR-34.2).
  No-show'lar puan veremez ve alamaz (FR-34.3). Puanlar kimseye gösterilmez ve ancak pencere
  kapanınca güven puanına girer (FR-35.1).
* İtiraz (FR-57.2): no-show işaretlenen katılımcı pencere kapanana kadar bir kez itiraz eder;
  itiraz moderasyon kuyruğuna düşer. Organizatör işaretlemeyi `attended` yaparsa bekleyen
  itiraz kabul edilmiş sayılır ve kuyruktan çıkar.

Katılımcılar (attendees): organizatör ve no-show olmayan onaylı katılımcılar. İptal edilen ya da
moderatörün kaldırdığı ilanda yoklama ve puanlama yoktur.

Değiştiren her işlem önce ilan satırını kilitler (participation_service ile aynı kilit); böylece
aynı kişiye iki puan veya iki itiraz yarışla yazılamaz.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import ApiError, field_error
from app.models.listing import Listing, ListingStatus, ModerationStatus
from app.models.moderation import ModerationCaseRecord
from app.models.notification import Notification, NotificationType
from app.models.participation import JoinRequest, JoinRequestStatus
from app.models.trust import Attendance, AttendanceStatus, DisputeStatus, NoShowDispute, Rating
from app.models.user import User
from app.schemas.common import ISTANBUL
from app.services import notification_service as notices
from app.services import participation_service
from app.services.trust_service import (
    RATING_WINDOW_CLOSES_AFTER_END,
    attendance_closes_at,
    ends_at,
    rating_window_closes_at,
)

T = NotificationType
ORGANIZER_CORRECTED_REASON = "The organizer changed the marking to attended."
ACCOUNT_DELETED_REASON = "The participant deleted their account."
# Bitmiş ilanları ararken en uzun etkinlik süresi için pay (FR-10: süre sınırı yok, makul üst
# sınır): yalnızca son günlerin ilanlarına bakılır.
_LOOKBACK = RATING_WINDOW_CLOSES_AFTER_END + timedelta(days=7)


# ───────── hatalar ─────────


def _not_found() -> ApiError:
    return ApiError(
        404, "NOT_FOUND", "Not found", "This listing does not exist or is no longer available."
    )


def _forbidden(detail: str) -> ApiError:
    return ApiError(403, "FORBIDDEN", "Not allowed", detail)


def _not_an_attendee() -> ApiError:
    return ApiError(
        403,
        "NOT_AN_ATTENDEE",
        "Not an attendee",
        "Only people who attended this activity can rate and be rated.",
    )


def _attendance_closed(detail: str) -> ApiError:
    return ApiError(409, "ATTENDANCE_WINDOW_CLOSED", "Attendance cannot be marked", detail)


def _rating_closed(detail: str) -> ApiError:
    return ApiError(409, "RATING_WINDOW_CLOSED", "Rating not possible", detail)


def _when(moment: datetime) -> str:
    return moment.astimezone(ISTANBUL).strftime("%d.%m.%Y %H:%M")


# ───────── durum ─────────


def took_place(listing: Listing) -> bool:
    """İptal edilen ve moderatörün kaldırdığı etkinlikte yoklama ve puanlama yoktur."""
    return (
        listing.status is not ListingStatus.CANCELLED
        and listing.moderation_status is not ModerationStatus.REMOVED
        and listing.status is not ListingStatus.DRAFT
    )


def has_ended(listing: Listing, now: datetime) -> bool:
    return now >= ends_at(listing)


def attendance_final(listing: Listing, now: datetime) -> bool:
    return now >= attendance_closes_at(listing)


def rating_window_open(listing: Listing, now: datetime) -> bool:
    return (
        took_place(listing)
        and attendance_final(listing, now)
        and now < rating_window_closes_at(listing)
    )


def approved_requests(listing: Listing) -> list[JoinRequest]:
    approved = [r for r in listing.join_requests if r.status is JoinRequestStatus.APPROVED]
    return sorted(approved, key=lambda r: r.approved_at or r.requested_at)


def marks_of(db: Session, listing: Listing) -> dict[uuid.UUID, Attendance]:
    return {
        row.user_id: row
        for row in db.scalars(select(Attendance).where(Attendance.listing_id == listing.id))
    }


def attendee_ids(db: Session, listing: Listing) -> list[uuid.UUID]:
    """Organizatör ve no-show olmayan onaylı katılımcılar (FR-34.3)."""
    marks = marks_of(db, listing)
    participants = [
        r.applicant_id
        for r in approved_requests(listing)
        if (mark := marks.get(r.applicant_id)) is None or mark.status != AttendanceStatus.NO_SHOW
    ]
    return [listing.organizer_id, *participants]


def _complete_if_due(listing: Listing, now: datetime) -> bool:
    """FR-33.1: bitmiş açık/dolu ilan `completed` olur. Kilitli ilan için; commit çağırana aittir.
    Tamamlandıysa True döner."""
    if listing.status not in (ListingStatus.OPEN, ListingStatus.FULL) or not has_ended(
        listing, now
    ):
        return False
    participation_service.refresh(listing, now)  # başlangıçta bekleyenler düşer (FR-25)
    listing.status = ListingStatus.COMPLETED
    listing.updated_at = now
    return True


def _locked_listing(db: Session, listing_id: uuid.UUID, now: datetime) -> Listing:
    listing = participation_service.lock_listing(db, listing_id)
    if listing is None or listing.status is ListingStatus.DRAFT:
        raise _not_found()
    _complete_if_due(listing, now)
    return listing


# ───────── yoklama (FR-33, US-39) ─────────


@dataclass(frozen=True)
class AttendanceEntry:
    user: User
    status: str  # attended, no_show, unmarked


@dataclass(frozen=True)
class AttendanceView:
    listing: Listing
    window_closes_at: datetime
    finalized: bool
    entries: list[AttendanceEntry]


def _attendance_view(db: Session, listing: Listing, now: datetime) -> AttendanceView:
    marks = marks_of(db, listing)
    finalized = attendance_final(listing, now)
    entries = []
    for request in approved_requests(listing):
        mark = marks.get(request.applicant_id)
        if mark is not None:
            status = mark.status
        else:
            status = AttendanceStatus.ATTENDED.value if finalized else "unmarked"  # FR-33.3
        entries.append(AttendanceEntry(user=request.applicant, status=status))
    return AttendanceView(
        listing=listing,
        window_closes_at=attendance_closes_at(listing),
        finalized=finalized,
        entries=entries,
    )


def _organizer_listing(db: Session, listing_id: uuid.UUID, user: User, now: datetime) -> Listing:
    listing = _locked_listing(db, listing_id, now)
    if listing.organizer_id != user.id:
        if listing.moderation_status is not ModerationStatus.VISIBLE and not (
            participation_service.is_approved_participant(listing, user)
        ):
            raise _not_found()
        raise _forbidden("Only the organizer can see and mark attendance.")
    return listing


def get_attendance(db: Session, listing_id: uuid.UUID, user: User) -> AttendanceView:
    now = clock.now()
    listing = _organizer_listing(db, listing_id, user, now)
    db.commit()  # _complete_if_due
    return _attendance_view(db, listing, now)


def mark_attendance(
    db: Session, listing_id: uuid.UUID, user: User, entries: list[tuple[uuid.UUID, str]]
) -> AttendanceView:
    """FR-33.2: yalnızca organizatör, bitişten sonraki 24 saat içinde. Aynı katılımcı yeniden
    işaretlenebilir; yeni no-show'a bildirim gider (FR-57.1)."""
    now = clock.now()
    listing = _organizer_listing(db, listing_id, user, now)
    if not took_place(listing):
        db.commit()
        raise _attendance_closed("This activity did not take place.")
    if not has_ended(listing, now):
        db.commit()
        raise _attendance_closed(
            f"Attendance can be marked after the activity ends ({_when(ends_at(listing))})."
        )
    if attendance_final(listing, now):
        db.commit()
        raise _attendance_closed(
            "Attendance can only be marked within 24 hours after the end of the activity."
        )

    participants = {r.applicant_id: r for r in approved_requests(listing)}
    seen: set[uuid.UUID] = set()
    for index, (user_id, _status) in enumerate(entries):
        if user_id not in participants:
            raise field_error(
                f"entries.{index}.userId",
                "not_a_participant",
                "This user is not an approved participant of the activity.",
            )
        if user_id in seen:
            raise field_error(
                f"entries.{index}.userId", "duplicate", "Each participant can be marked once."
            )
        seen.add(user_id)

    marks = marks_of(db, listing)
    for user_id, status in entries:
        mark = marks.get(user_id)
        was_no_show = mark is not None and mark.status == AttendanceStatus.NO_SHOW
        if mark is None:
            mark = Attendance(listing_id=listing.id, user_id=user_id)
            db.add(mark)
        mark.status = status
        mark.marked_at = now
        if status == AttendanceStatus.NO_SHOW and not was_no_show:
            _notify_no_show(db, listing, participants[user_id])
        elif status == AttendanceStatus.ATTENDED and was_no_show:
            _close_pending_dispute(db, listing.id, user_id, now)
    db.commit()
    return _attendance_view(db, listing, now)


def _notify_no_show(db: Session, listing: Listing, request: JoinRequest) -> None:
    """FR-27.3, FR-57.1: itiraz edilebileceğini ve son tarihi söyler."""
    notices.notify(
        db,
        request.applicant_id,
        T.MARKED_NO_SHOW,
        "Gelmedi olarak işaretlendin",
        f'"{listing.title}" etkinliğinin organizatörü seni gelmedi olarak işaretledi. Yanlışsa '
        f"{_when(rating_window_closes_at(listing))} tarihine kadar itiraz edebilirsin.",
        listing_id=listing.id,
        join_request_id=request.id,
    )


def _close_pending_dispute(
    db: Session, listing_id: uuid.UUID, user_id: uuid.UUID, now: datetime
) -> None:
    """Organizatör no-show'u düzeltti: bekleyen itiraz kabul edilmiş sayılır ve kuyruktan çıkar.
    Bu bir moderatör kararı değildir (`decided_by` boş)."""
    dispute = db.scalar(
        select(NoShowDispute).where(
            NoShowDispute.listing_id == listing_id,
            NoShowDispute.user_id == user_id,
            NoShowDispute.status == DisputeStatus.PENDING.value,
        )
    )
    if dispute is None:
        return
    dispute.status = DisputeStatus.ACCEPTED.value
    dispute.decided_at = now
    dispute.decision_reason = ORGANIZER_CORRECTED_REASON
    _resolve_case(db, dispute, None, "accept", ORGANIZER_CORRECTED_REASON, now)


# ───────── puanlama (FR-34, FR-35, US-24) ─────────


@dataclass(frozen=True)
class RatingTask:
    user: User
    rated_by_me: bool


@dataclass(frozen=True)
class RatingTasks:
    window_open: bool
    window_closes_at: datetime | None
    attendees: list[RatingTask]


def _visible_listing(db: Session, listing_id: uuid.UUID) -> Listing:
    listing = db.get(Listing, listing_id)
    if listing is None or listing.status is ListingStatus.DRAFT:
        raise _not_found()
    return listing


def _took_part(listing: Listing, user: User) -> bool:
    return listing.organizer_id == user.id or participation_service.is_approved_participant(
        listing, user
    )


def rating_tasks(db: Session, listing_id: uuid.UUID, user: User) -> RatingTasks:
    """Diğer katılımcılar ve onları puanlayıp puanlamadığım; aldığım puanlar hiç gösterilmez
    (FR-35.1). Yoklama kesinleşmeden liste boştur."""
    now = clock.now()
    listing = _visible_listing(db, listing_id)
    if not _took_part(listing, user):
        if listing.moderation_status is not ModerationStatus.VISIBLE:
            raise _not_found()
        raise _not_an_attendee()
    if not took_place(listing):
        return RatingTasks(window_open=False, window_closes_at=None, attendees=[])
    if not attendance_final(listing, now):
        # Yoklama kesinleşmedi: kimin katılımcı olduğu henüz belli değil (FR-34.1).
        return RatingTasks(
            window_open=False, window_closes_at=rating_window_closes_at(listing), attendees=[]
        )
    attendees = attendee_ids(db, listing)
    if user.id not in attendees:
        raise _not_an_attendee()  # no-show (FR-34.3)
    rated = set(
        db.scalars(
            select(Rating.ratee_id).where(
                Rating.listing_id == listing.id, Rating.rater_id == user.id
            )
        )
    )
    people = {u.id: u for u in db.scalars(select(User).where(User.id.in_(attendees)))}
    return RatingTasks(
        window_open=rating_window_open(listing, now),
        window_closes_at=rating_window_closes_at(listing),
        attendees=[
            RatingTask(user=people[uid], rated_by_me=uid in rated)
            for uid in attendees
            if uid != user.id and uid in people and not people[uid].is_deleted
        ],
    )


def rate(db: Session, listing_id: uuid.UUID, user: User, ratee_id: uuid.UUID, stars: int) -> Rating:
    """FR-34.2: pencere açıkken, katılımcıdan katılımcıya bir kez."""
    now = clock.now()
    listing = _locked_listing(db, listing_id, now)
    if not _took_part(listing, user):
        db.commit()
        if listing.moderation_status is not ModerationStatus.VISIBLE:
            raise _not_found()
        raise _not_an_attendee()
    if not took_place(listing):
        db.commit()
        raise _rating_closed("This activity did not take place.")
    if not attendance_final(listing, now):
        db.commit()
        raise _rating_closed(
            f"Rating opens when the attendance is final ({_when(attendance_closes_at(listing))})."
        )
    if now >= rating_window_closes_at(listing):
        db.commit()
        raise _rating_closed("The rating window of this activity has closed.")
    attendees = attendee_ids(db, listing)
    if user.id not in attendees:
        db.commit()
        raise _not_an_attendee()
    ratee = db.get(User, ratee_id)
    if ratee_id == user.id:
        raise field_error("rateeId", "own_account", "You cannot rate yourself.")
    if ratee_id not in attendees or ratee is None or ratee.is_deleted:
        raise field_error("rateeId", "not_an_attendee", "This person did not attend the activity.")
    already = db.scalar(
        select(Rating.id).where(
            Rating.listing_id == listing.id,
            Rating.rater_id == user.id,
            Rating.ratee_id == ratee_id,
        )
    )
    if already is not None:
        db.commit()
        raise _already_rated()
    rating = Rating(
        id=uuid.uuid4(),
        listing_id=listing.id,
        rater_id=user.id,
        ratee_id=ratee_id,
        stars=stars,
        created_at=now,
    )
    db.add(rating)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise _already_rated() from exc
    return rating


def _already_rated() -> ApiError:
    return ApiError(409, "ALREADY_RATED", "Already rated", "You have already rated this person.")


# ───────── no-show itirazı (FR-57, US-45) ─────────


def _case_for(db: Session, dispute: NoShowDispute) -> ModerationCaseRecord | None:
    return db.scalar(
        select(ModerationCaseRecord).where(
            ModerationCaseRecord.kind == "no_show_dispute",
            ModerationCaseRecord.content_id == dispute.id,
        )
    )


def _resolve_case(
    db: Session,
    dispute: NoShowDispute,
    moderator: User | None,
    decision: str,
    reason: str | None,
    now: datetime,
) -> None:
    case = _case_for(db, dispute)
    if case is None or case.status != "open":
        return
    case.status = "resolved"
    case.decision = decision
    case.decision_reason = reason
    case.decided_by_id = moderator.id if moderator else None
    case.decided_at = now


def dispute_no_show(
    db: Session, listing_id: uuid.UUID, user: User, explanation: str
) -> NoShowDispute:
    """FR-57.2: no-show işaretlenen katılımcı, puanlama penceresi kapanana kadar bir kez."""
    now = clock.now()
    listing = _locked_listing(db, listing_id, now)
    mark = db.get(Attendance, (listing.id, user.id))
    if mark is None or mark.status != AttendanceStatus.NO_SHOW:
        db.commit()
        if not _took_part(listing, user) and (
            listing.moderation_status is not ModerationStatus.VISIBLE
        ):
            raise _not_found()
        raise _forbidden("Only a participant marked as a no-show can dispute the marking.")
    if now >= rating_window_closes_at(listing):
        db.commit()
        raise _rating_closed(
            "A no-show can only be disputed until the rating window of the activity closes."
        )
    if db.scalar(
        select(NoShowDispute.id).where(
            NoShowDispute.listing_id == listing.id, NoShowDispute.user_id == user.id
        )
    ):
        db.commit()
        raise _dispute_exists()
    dispute = NoShowDispute(
        id=uuid.uuid4(),
        listing_id=listing.id,
        user_id=user.id,
        explanation=explanation,
        status=DisputeStatus.PENDING.value,
        created_at=now,
    )
    db.add(dispute)
    db.flush()
    db.add(
        ModerationCaseRecord(
            id=uuid.uuid4(),
            kind="no_show_dispute",
            content_type="no_show",
            content_id=dispute.id,
            reason="no_show_dispute",
            source="dispute",
            status="open",
            created_at=now,
        )
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise _dispute_exists() from exc
    return dispute


def _dispute_exists() -> ApiError:
    return ApiError(
        409,
        "DISPUTE_ALREADY_EXISTS",
        "Already disputed",
        "You have already disputed the no-show marking of this activity.",
    )


def lock_dispute(db: Session, dispute_id: uuid.UUID) -> tuple[NoShowDispute, Listing]:
    """İtirazı, ilanını kilitleyerek yükler (yoklamayı değiştiren işlemlerle aynı kilit)."""
    listing_id = db.scalar(select(NoShowDispute.listing_id).where(NoShowDispute.id == dispute_id))
    if listing_id is None:
        raise ApiError(404, "NOT_FOUND", "Not found", "This dispute does not exist.")
    listing = participation_service.lock_listing(db, listing_id)
    dispute = db.scalar(
        select(NoShowDispute)
        .where(NoShowDispute.id == dispute_id)
        .execution_options(populate_existing=True)
    )
    return dispute, listing


def apply_dispute_decision(
    db: Session,
    moderator: User,
    dispute: NoShowDispute,
    listing: Listing,
    decision: str,
    reason: str | None,
    now: datetime,
) -> None:
    """FR-57.3, FR-57.4: kabul no-show'u kaldırır (güven puanı kendiliğinden düzelir, FR-36.3);
    ret kaydı bırakır. İki durumda da kullanıcıya bildirim gider (FR-27.3). Pencere kapandıktan
    sonra da karar verilebilir (US-45-S2). İtiraz bekliyor olmalı; commit çağırana aittir."""
    if decision == "accept":
        dispute.status = DisputeStatus.ACCEPTED.value
        mark = db.get(Attendance, (listing.id, dispute.user_id))
        if mark is not None and mark.status == AttendanceStatus.NO_SHOW:
            mark.status = AttendanceStatus.ATTENDED.value
            mark.marked_at = now
        title = "İtirazın kabul edildi"
        body = (
            f'"{listing.title}" etkinliğindeki no-show itirazın kabul edildi; işaretleme '
            "kaldırıldı ve güven puanın yeniden hesaplandı."
        )
    else:
        dispute.status = DisputeStatus.REJECTED.value
        title = "İtirazın reddedildi"
        body = f'"{listing.title}" etkinliğindeki no-show itirazın reddedildi.'
        if reason:
            body += f" Gerekçe: {reason}"
    dispute.decided_at = now
    dispute.decided_by_id = moderator.id
    dispute.decision_reason = reason
    notices.notify(db, dispute.user_id, T.DISPUTE_DECIDED, title, body, listing_id=listing.id)
    _resolve_case(db, dispute, moderator, decision, reason, now)


def close_disputes_of(db: Session, user_id: uuid.UUID, now: datetime) -> None:
    """Hesap silmede: bekleyen itirazlar kuyruktan çıkar. Commit çağırana aittir."""
    disputes = db.scalars(
        select(NoShowDispute).where(
            NoShowDispute.user_id == user_id,
            NoShowDispute.status == DisputeStatus.PENDING.value,
        )
    ).all()
    for dispute in disputes:
        dispute.status = DisputeStatus.REJECTED.value
        dispute.decided_at = now
        dispute.decision_reason = ACCOUNT_DELETED_REASON
        case = _case_for(db, dispute)
        if case is not None and case.status == "open":
            case.status = "resolved"
            case.decision_reason = ACCOUNT_DELETED_REASON
            case.decided_at = now


# ───────── arka plan görevi ─────────


def _sent(db: Session, key: str) -> bool:
    return db.scalar(select(Notification.id).where(Notification.dedup_key == key)) is not None


def process_due(db: Session, now: datetime) -> int:
    """Biten ilanları tamamlar ve organizatöre yoklama hatırlatması gönderir (FR-33.1, FR-27.2);
    yoklaması kesinleşen ilanların katılımcılarına puanlama penceresinin açıldığını bildirir
    (FR-34.1, FR-27.2). Her bildirim bir kez gider (`dedup_key`). İşlenen ilan sayısını döner.

    Arka plan görevi çağırır (services/jobs.py).
    """
    started = db.scalars(
        select(Listing.id).where(
            Listing.status.in_([ListingStatus.OPEN, ListingStatus.FULL]),
            Listing.start_time <= now,
        )
    ).all()
    processed = 0
    for listing_id in started:
        listing = participation_service.lock_listing(db, listing_id)
        if listing is None or not _complete_if_due(listing, now):
            db.commit()
            continue
        if took_place(listing) and approved_requests(listing):
            key = f"attendance:{listing.id}"
            if not _sent(db, key):
                notices.notify(
                    db,
                    listing.organizer_id,
                    T.ACTIVITY_REMINDER,
                    "Yoklamayı işaretle",
                    f'"{listing.title}" bitti. Kimin geldiğini '
                    f"{_when(attendance_closes_at(listing))} tarihine kadar işaretleyebilirsin; "
                    "işaretlemediklerin gelmiş sayılır.",
                    listing_id=listing.id,
                    dedup_key=key,
                )
        db.commit()
        processed += 1

    recent = db.scalars(
        select(Listing).where(
            Listing.status == ListingStatus.COMPLETED,
            Listing.moderation_status != ModerationStatus.REMOVED,
            Listing.start_time > now - _LOOKBACK,
            Listing.start_time <= now,
        )
    ).all()
    for listing in recent:
        if not rating_window_open(listing, now) or not approved_requests(listing):
            continue
        for user_id in attendee_ids(db, listing):
            key = f"rating:{listing.id}:{user_id}"
            if _sent(db, key):
                continue
            notices.notify(
                db,
                user_id,
                T.RATING_WINDOW_OPENED,
                "Katılımcıları puanla",
                f'"{listing.title}" için diğer katılımcıları '
                f"{_when(rating_window_closes_at(listing))} tarihine kadar puanlayabilirsin.",
                listing_id=listing.id,
                dedup_key=key,
            )
        processed += 1
    try:
        db.commit()
    except IntegrityError:  # Başka bir örnek aynı bildirimi aynı anda yazdı.
        db.rollback()
    return processed
