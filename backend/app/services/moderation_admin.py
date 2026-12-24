"""Moderasyon paneli iş kuralları (WBS-15.1, #51; FR-46 – FR-50, FR-56, NFR-20).

* Şikayet (FR-47): aynı hedef için açık tek "report" kaydı vardır; şikayetler ona bağlanır.
* Kuyruk (FR-48): işaretlenen içerik ve şikayetler, tarihe göre tek listede.
* Karar (FR-49): içeriği geri getir veya kaldır; yazara gerekçeyle bildirim gider. Bio'da
  (içerik id'si = kullanıcı id'si) kaldırılan bio silinir ve durumu `removed` olur.
* Kulüp başvurusu (FR-51, US-33): onayla veya gerekçeyle reddet; başvurana bildirim
  gider, onayda başvuran ilk yönetici olur (FR-14.2).
* Askıya alma ve ban (FR-50, FR-56): giriş yapamaz, oturumları kapanır, yaklaşan ilanları
  iptal edilir; ban'de adresleri yasaklı listesine girer. Başkalarının etkinliklerinde,
  başlangıçta hâlâ askıda olacaksa yeri bekleme listesine açılır (participation_service).
* Her moderatör kararı `moderator_actions`'a yazılır (NFR-20).
* No-show itirazı (FR-57.3, #49): kabul et veya reddet; kabul no-show'u kaldırır, iki durumda
  da kullanıcıya bildirim gider (services/rating_service.py).
"""

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from app.core import clock
from app.core.errors import ApiError, field_error
from app.core.security import email_fingerprint
from app.models.club import Club, ClubMember, ClubRole, ClubStatus
from app.models.listing import Listing, ListingStatus, ModerationStatus
from app.models.message import BoardMessage
from app.models.moderation import ModerationCaseRecord, ModerationKeyword, ModeratorAction, Report
from app.models.notification import NotificationType
from app.models.participation import JoinRequestStatus
from app.models.trust import DisputeStatus, NoShowDispute
from app.models.user import BioStatus, User, UserRole
from app.models.verification import BannedEmail
from app.moderation.text import normalize
from app.repositories import users
from app.schemas.common import ISTANBUL
from app.services import (
    bans,
    board_service,
    listing_service,
    participation_service,
    rating_service,
)
from app.services import notification_service as notices

T = NotificationType

# Silinmiş pano mesajı, gönderildikten sonra bu süre içinde şikayet edilebilir (#170).
DELETED_MESSAGE_REPORT_WINDOW = timedelta(days=7)


# ───────── yardımcılar ─────────


def _not_found(what: str) -> ApiError:
    return ApiError(404, "NOT_FOUND", "Not found", f"This {what} does not exist.")


def record_action(
    db: Session,
    moderator: User,
    action: str,
    target_type: str,
    target_id: uuid.UUID,
    reason: str | None = None,
) -> None:
    """NFR-20: kim, ne zaman, neye, neden. Commit çağırana aittir."""
    db.add(
        ModeratorAction(
            id=uuid.uuid4(),
            moderator_id=moderator.id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            reason=reason,
            created_at=clock.now(),
        )
    )


def is_suspended(user: User, now: datetime) -> bool:
    return user.is_suspended_at(now)


def suspended_error(user: User) -> ApiError:
    if user.banned_at is not None:
        detail = "Your account has been banned."
    else:
        until = user.suspended_until.astimezone(ISTANBUL).isoformat()
        detail = f"Your account is suspended until {until}."
    return ApiError(403, "ACCOUNT_SUSPENDED", "Account suspended", detail)


# ───────── şikayet (FR-47, US-29) ─────────


def _report_target(
    db: Session, reporter: User, target_type: str, target_id: uuid.UUID
) -> uuid.UUID | None:
    """Hedefi doğrular ve içerikten sorumlu kullanıcıyı döner."""
    if target_type == "listing":
        listing = db.get(Listing, target_id)
        if listing is None or not listing_service.can_view(listing, reporter):
            raise _not_found("listing")
        owner_id = listing.organizer_id
    elif target_type == "message":
        message = db.get(BoardMessage, target_id)
        listing = db.get(Listing, message.listing_id) if message else None
        if (
            message is None
            or listing is None
            or reporter.id not in board_service.members(listing)
            # #170: silinen mesaj, gönderildikten sonra 7 gün şikayet edilebilir (silinerek
            # kanıt yok edilmesin); moderatörün baktığı panoda hâlâ görünür.
            or (
                message.deleted_at is not None
                and clock.now() - message.created_at >= DELETED_MESSAGE_REPORT_WINDOW
            )
        ):
            raise _not_found("message")
        if message.moderation_status == "removed":
            raise ApiError(
                409,
                "INVALID_REQUEST_STATE",
                "Already removed",
                "A moderator has already removed this message.",
            )
        owner_id = message.author_id
    else:
        if users.get_by_id(db, target_id) is None:
            raise _not_found("user")
        owner_id = target_id
    if owner_id == reporter.id:
        raise field_error("targetId", "own_content", "You cannot report your own content.")
    return owner_id


def create_report(
    db: Session,
    reporter: User,
    target_type: str,
    target_id: uuid.UUID,
    reason: str,
    comment: str | None,
) -> Report:
    _report_target(db, reporter, target_type, target_id)
    now = clock.now()
    case = db.scalar(
        select(ModerationCaseRecord).where(
            ModerationCaseRecord.kind == "report",
            ModerationCaseRecord.content_type == target_type,
            ModerationCaseRecord.content_id == target_id,
            ModerationCaseRecord.status == "open",
        )
    )
    if case is None:
        case = ModerationCaseRecord(
            id=uuid.uuid4(),
            kind="report",
            content_type=target_type,
            content_id=target_id,
            reason=reason,
            source="report",
            status="open",
            created_at=now,
        )
        db.add(case)
        db.flush()
    elif db.scalar(
        select(Report.id).where(Report.case_id == case.id, Report.reporter_id == reporter.id)
    ):
        raise ApiError(
            409, "ALREADY_EXISTS", "Already reported", "Your report has already been received."
        )
    report = Report(
        id=uuid.uuid4(),
        case_id=case.id,
        reporter_id=reporter.id,
        target_type=target_type,
        target_id=target_id,
        reason=reason,
        comment=comment,
        created_at=now,
    )
    db.add(report)
    try:
        db.commit()
    except IntegrityError as exc:  # Aynı kullanıcının eşzamanlı iki şikayeti.
        db.rollback()
        raise ApiError(
            409, "ALREADY_EXISTS", "Already reported", "Your report has already been received."
        ) from exc
    return report


# ───────── kuyruk (FR-48, US-30) ─────────


@dataclass(frozen=True)
class ReportView:
    """Bir şikayet ve şikayet eden (US-30-S1). Hesabı silinen şikayetçide `reporter` None."""

    report: Report
    reporter: User | None


@dataclass(frozen=True)
class QueueEntry:
    case: ModerationCaseRecord
    subject_type: str
    preview: str
    concerned_user: User | None
    reason: str
    report_count: int
    actions: list[str]
    # Şikayet kaydının şikayetleri, en eskiden yeniye; diğer türlerde boş.
    reports: list[ReportView]


def _subject(db: Session, case: ModerationCaseRecord) -> tuple[str, User | None]:
    """(önizleme, sorumlu kullanıcı). Silinmiş içerikte önizleme boş olabilir."""
    if case.content_type == "listing":
        listing = db.get(Listing, case.content_id)
        if listing is None:
            return "", None
        return f"{listing.title}\n{listing.description}"[:300], listing.organizer
    if case.content_type == "message":
        message = db.get(BoardMessage, case.content_id)
        if message is None:
            return "", None
        return message.body[:300], message.author
    if case.content_type == "no_show":
        dispute = db.get(NoShowDispute, case.content_id)
        listing = db.get(Listing, dispute.listing_id) if dispute else None
        if dispute is None or listing is None:
            return "", None
        return f"{listing.title}\n{dispute.explanation}"[:300], dispute.user
    if case.content_type == "club":
        club = db.get(Club, case.content_id)
        if club is None:
            return "", None
        requester = users.get_by_id(db, club.requested_by_id) if club.requested_by_id else None
        return f"{club.name}\n{club.description}"[:300], requester
    user = users.get_by_id(db, case.content_id)
    if user is None:
        return "", None
    if case.content_type == "bio":
        # Güncel bio; yazar ya da moderatör sildiyse boş.
        return (user.bio or "")[:300], user
    return user.display_name, user


def _actions(case: ModerationCaseRecord) -> list[str]:
    if case.status != "open":
        return []
    if case.kind == "club_request":
        return ["approve", "reject"]
    if case.kind == "no_show_dispute":
        return ["accept", "reject"]
    if case.content_type == "user":
        return ["restore", "suspend", "ban"]  # restore: kural ihlali yok, kayıt kapanır
    return ["restore", "remove", "suspend", "ban"]


def queue(
    db: Session, kinds: list[str] | None, status: str, page: int, page_size: int
) -> tuple[list[QueueEntry], int]:
    query = select(ModerationCaseRecord).where(ModerationCaseRecord.status == status)
    if kinds:
        query = query.where(ModerationCaseRecord.kind.in_(kinds))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    cases = db.scalars(
        query.order_by(ModerationCaseRecord.created_at, ModerationCaseRecord.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    reports = _reports_of(db, [case.id for case in cases])
    return [entry(db, case, reports.get(case.id, [])) for case in cases], total


def _reports_of(db: Session, case_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[ReportView]]:
    """Verilen kayıtların şikayetleri ve şikayet edenler tek sorguda (sayfa başına sabit)."""
    if not case_ids:
        return {}
    rows = db.execute(
        select(Report, User)
        .outerjoin(User, User.id == Report.reporter_id)
        .where(Report.case_id.in_(case_ids))
        .order_by(Report.created_at, Report.id)
    ).all()
    grouped: dict[uuid.UUID, list[ReportView]] = {}
    for report, reporter in rows:
        # Silinmiş hesap (anonimleştirilmiş) şikayetçi olarak gösterilmez.
        shown = reporter if reporter is not None and not reporter.is_deleted else None
        grouped.setdefault(report.case_id, []).append(ReportView(report=report, reporter=shown))
    return grouped


def entry(
    db: Session, case: ModerationCaseRecord, reports: list[ReportView] | None = None
) -> QueueEntry:
    """`reports` verilmezse bu kaydınkiler yüklenir (tek kayıt yanıtı, ör. karar sonrası)."""
    preview, concerned = _subject(db, case)
    if reports is None:
        reports = _reports_of(db, [case.id]).get(case.id, [])
    return QueueEntry(
        case=case,
        subject_type=case.content_type,
        preview=preview,
        concerned_user=concerned,
        reason=case.reason,
        report_count=len(reports),
        actions=_actions(case),
        reports=reports,
    )


# ───────── karar (FR-49, US-30-S2, US-31-S1) ─────────


def _apply_to_listing(db: Session, listing: Listing, action: str, reason: str) -> None:
    if action == "remove":
        listing.moderation_status = ModerationStatus.REMOVED
        notices.notify(
            db,
            listing.organizer_id,
            T.CONTENT_REMOVED,
            "Your listing was removed",
            f'A moderator removed "{listing.title}": {reason}',
            listing_id=listing.id,
        )
        for request in listing.join_requests:
            if request.status in (
                JoinRequestStatus.APPROVED,
                JoinRequestStatus.WAITLISTED,
                JoinRequestStatus.OFFERED,
            ):
                notices.notify(
                    db,
                    request.applicant_id,
                    T.LISTING_REMOVED,
                    "Activity removed",
                    f'A moderator removed "{listing.title}".',
                    listing_id=listing.id,
                    join_request_id=request.id,
                )
    else:
        listing.moderation_status = ModerationStatus.VISIBLE
        notices.notify(
            db,
            listing.organizer_id,
            T.CONTENT_RESTORED,
            "Your listing is visible again",
            f'"{listing.title}" was reviewed and is shown to everyone again.',
            listing_id=listing.id,
        )
    listing.updated_at = clock.now()


def _apply_to_message(db: Session, message: BoardMessage, action: str, reason: str) -> None:
    message.moderation_status = "removed" if action == "remove" else "visible"
    message.updated_at = clock.now()  # changedSince yoklamasında görünsün (FR-31)
    if message.author_id is None:
        return
    if action == "remove":
        notices.notify(
            db,
            message.author_id,
            T.CONTENT_REMOVED,
            "Your message was removed",
            f"A message you wrote on a board was removed: {reason}",
            listing_id=message.listing_id,
        )
    else:
        notices.notify(
            db,
            message.author_id,
            T.CONTENT_RESTORED,
            "Your message is visible again",
            "Your message was reviewed and is shown to the other members again.",
            listing_id=message.listing_id,
        )


def _apply_to_bio(db: Session, user: User, action: str, reason: str) -> None:
    """Bio kararı (#25). Kaldırılan bio silinir; yazar yeni bir bio yazabilir ve o da
    denetimden geçer (bkz. services/profile_service.py)."""
    if user.is_deleted:
        return  # Hesap silmede bio ve açık kaydı zaten kalkar; silinmiş hesaba bildirim gitmez.
    if action == "remove":
        user.bio = None
        user.bio_status = BioStatus.REMOVED
        notices.notify(
            db,
            user.id,
            T.CONTENT_REMOVED,
            "Your bio was removed",
            f"A moderator removed the bio on your profile: {reason}",
        )
    else:
        user.bio_status = BioStatus.VISIBLE
        notices.notify(
            db,
            user.id,
            T.CONTENT_RESTORED,
            "Your bio is visible again",
            "The bio on your profile was reviewed and is shown to other users again.",
        )


def decide(
    db: Session, moderator: User, case_id: uuid.UUID, action: str, reason: str
) -> ModerationCaseRecord:
    """`remove` içeriği herkesten gizler ve aynı içerik için açık tüm kayıtları kapatır;
    `restore` içeriği görünür yapar ve yalnızca bu kaydı kapatır."""
    case = db.get(ModerationCaseRecord, case_id)
    if case is None:
        raise _not_found("moderation case")
    if case.kind == "club_request":
        raise ApiError(
            409,
            "INVALID_REQUEST_STATE",
            "Action not available",
            "Approve or reject club requests with the club request decision.",
        )
    if case.kind == "no_show_dispute":
        raise ApiError(
            409,
            "INVALID_REQUEST_STATE",
            "Action not available",
            "Accept or reject no-show disputes with the dispute decision.",
        )
    if case.status != "open":
        raise ApiError(
            409, "INVALID_REQUEST_STATE", "Already decided", "This item has already been resolved."
        )
    if action == "remove":
        if case.content_type == "listing":
            listing = db.get(Listing, case.content_id)
            if listing is not None:
                _apply_to_listing(db, listing, action, reason)
        elif case.content_type == "message":
            message = db.get(BoardMessage, case.content_id)
            if message is not None:
                _apply_to_message(db, message, action, reason)
        elif case.content_type == "bio":
            user = users.get_by_id(db, case.content_id)
            if user is not None:
                _apply_to_bio(db, user, action, reason)
        else:
            # Kullanıcıyla ilgili şikayetler askıya alma veya ban ile sonuçlanır.
            raise ApiError(
                409,
                "INVALID_REQUEST_STATE",
                "Action not available",
                "Use suspension for users; this content cannot be removed here.",
            )
    elif case.kind == "flagged_content":
        # Geri getirme yalnızca işaretlenmiş içerikte görünürlüğü değiştirir; şikayeti kapatmak
        # (kural ihlali yok) içeriği olduğu gibi bırakır.
        if case.content_type == "listing":
            listing = db.get(Listing, case.content_id)
            if listing is not None:
                _apply_to_listing(db, listing, action, reason)
        elif case.content_type == "message":
            message = db.get(BoardMessage, case.content_id)
            if message is not None:
                _apply_to_message(db, message, action, reason)
        elif case.content_type == "bio":
            user = users.get_by_id(db, case.content_id)
            if user is not None:
                _apply_to_bio(db, user, action, reason)

    now = clock.now()
    targets = [case]
    if action == "remove":
        targets = db.scalars(
            select(ModerationCaseRecord).where(
                ModerationCaseRecord.content_type == case.content_type,
                ModerationCaseRecord.content_id == case.content_id,
                ModerationCaseRecord.status == "open",
            )
        ).all()
    for target in targets:
        target.status = "resolved"
        target.decision = action
        target.decision_reason = reason
        target.decided_by_id = moderator.id
        target.decided_at = now
    record_action(db, moderator, action, case.content_type, case.content_id, reason)
    db.commit()
    db.refresh(case)
    return case


# ───────── kulüp başvurusu (FR-51, FR-14.2, US-33, US-13-S2) ─────────


def decide_club_request(
    db: Session, moderator: User, club_id: uuid.UUID, decision: str, reason: str | None
) -> Club:
    """`approve` kulübü aktif yapar ve başvuranı ilk yönetici olarak ekler; `reject` kulübü
    oluşturmaz (kayıt `rejected` kalır, başvuran aynı adla yeniden başvurabilir)."""
    club = db.scalar(select(Club).where(Club.id == club_id).with_for_update(of=Club))
    if club is None:
        raise _not_found("club request")
    if club.status != ClubStatus.PENDING.value:
        raise ApiError(
            409,
            "INVALID_REQUEST_STATE",
            "Already decided",
            "This club request has already been decided.",
        )
    if decision == "reject" and not reason:
        raise field_error(
            "reason", "reason_required", "Give a reason when rejecting a club request."
        )
    now = clock.now()
    requester_id = club.requested_by_id
    requester = users.get_by_id(db, requester_id) if requester_id else None
    if decision == "approve":
        if requester is None or requester.is_deleted:
            # FR-15.5: kulübün en az bir yöneticisi olmalı; başvuranın hesabı silinmiş.
            raise ApiError(
                409,
                "INVALID_REQUEST_STATE",
                "Not possible",
                "The requester's account no longer exists; reject this request instead.",
            )
        club.status = ClubStatus.ACTIVE.value
        db.add(
            ClubMember(
                club_id=club.id, user_id=requester_id, role=ClubRole.ADMIN.value, created_at=now
            )
        )
        notices.notify(
            db,
            requester_id,
            T.CLUB_REQUEST_DECIDED,
            "Club request approved",
            f'"{club.name}" was approved. You are now its administrator.',
            club_id=club.id,
        )
    else:
        club.status = ClubStatus.REJECTED.value
        if requester is not None and not requester.is_deleted:
            notices.notify(
                db,
                requester_id,
                T.CLUB_REQUEST_DECIDED,
                "Club request rejected",
                f'Your request for "{club.name}" was rejected: {reason}',
                club_id=club.id,
            )
    club.decided_at = now
    club.updated_at = now
    cases = db.scalars(
        select(ModerationCaseRecord).where(
            ModerationCaseRecord.kind == "club_request",
            ModerationCaseRecord.content_id == club.id,
            ModerationCaseRecord.status == "open",
        )
    ).all()
    for case in cases:
        case.status = "resolved"
        case.decision = decision
        case.decision_reason = reason
        case.decided_by_id = moderator.id
        case.decided_at = now
    record_action(db, moderator, f"club_{decision}", "club", club.id, reason)
    db.commit()
    db.refresh(club)
    return club


# ───────── no-show itirazı (FR-57.3, FR-57.4, US-45) ─────────


def decide_dispute(
    db: Session, moderator: User, dispute_id: uuid.UUID, decision: str, reason: str | None
) -> NoShowDispute:
    """Kabul no-show'u kaldırır ve güven puanı cezasız hesaplanır (FR-36.3); ret kaydı bırakır.
    İki durumda da kullanıcıya bildirim gider (FR-27.3) ve karar kaydedilir (NFR-20)."""
    dispute, listing = rating_service.lock_dispute(db, dispute_id)
    if dispute.status != DisputeStatus.PENDING.value:
        raise ApiError(
            409,
            "INVALID_REQUEST_STATE",
            "Already decided",
            "This dispute has already been decided.",
        )
    now = clock.now()
    rating_service.apply_dispute_decision(db, moderator, dispute, listing, decision, reason, now)
    record_action(db, moderator, f"dispute_{decision}", "no_show", dispute.id, reason)
    db.commit()
    db.refresh(dispute)
    return dispute


# ───────── askıya alma ve ban (FR-50, FR-56, US-31-S2..S4, US-44) ─────────


ORGANIZER_SUSPENDED_REASON = "The organizer's account was suspended."


@dataclass(frozen=True)
class SuspensionResult:
    user: User
    cancelled_listings: int


def _cancel_upcoming_listings(db: Session, user: User, now: datetime) -> int:
    listings = db.scalars(
        select(Listing).where(
            Listing.organizer_id == user.id,
            Listing.status.in_([ListingStatus.OPEN, ListingStatus.FULL]),
            # Moderatörün zaten kaldırdığı ilan için katılımcılara ikinci bildirim gitmesin.
            Listing.moderation_status != ModerationStatus.REMOVED,
            Listing.start_time > now,
        )
    ).all()
    for listing in listings:
        listing_service.cancel_without_check(db, listing, now, ORGANIZER_SUSPENDED_REASON)
    return len(listings)


def _resolve_user_reports(
    db: Session, moderator: User, user: User, decision: str, reason: str, now: datetime
) -> None:
    """Kullanıcı hakkındaki açık şikayetler askıya alma veya ban kararıyla kapanır. İlan ve
    mesaj şikayetleri açık kalır; onlar içerik kararı bekler."""
    cases = db.scalars(
        select(ModerationCaseRecord).where(
            ModerationCaseRecord.kind == "report",
            ModerationCaseRecord.content_type == "user",
            ModerationCaseRecord.content_id == user.id,
            ModerationCaseRecord.status == "open",
        )
    ).all()
    for case in cases:
        case.status = "resolved"
        case.decision = decision
        case.decision_reason = reason
        case.decided_by_id = moderator.id
        case.decided_at = now


def suspend(
    db: Session,
    moderator: User,
    user_id: uuid.UUID,
    permanent: bool,
    until: datetime | None,
    reason: str,
) -> SuspensionResult:
    user = users.get_by_id(db, user_id)
    if user is None:
        raise _not_found("user")
    if user.id == moderator.id:
        raise ApiError(409, "INVALID_REQUEST_STATE", "Not possible", "You cannot suspend yourself.")
    if user.role is UserRole.MODERATOR:
        raise ApiError(
            409,
            "INVALID_REQUEST_STATE",
            "Not possible",
            "Moderator accounts cannot be suspended here.",
        )
    now = clock.now()
    if permanent:
        user.banned_at = now
        user.suspended_until = None
        bans.ban_addresses(db, user)  # FR-56, US-44
        notices.notify(
            db,
            user.id,
            T.ACCOUNT_BANNED,
            "Your account was closed",
            f"Your account was closed permanently: {reason}",
        )
    else:
        if until is None:
            raise field_error(
                "until", "until_required", "Choose until when the account is suspended."
            )
        if until <= now:
            raise field_error("until", "until_in_past", "The suspension must end in the future.")
        user.banned_at = None
        user.suspended_until = until
        notices.notify(
            db,
            user.id,
            T.ACCOUNT_SUSPENDED,
            "Your account was suspended",
            f"Your account is suspended until {notices.format_time(until)}: {reason}",
        )
    user.suspension_reason = reason
    # Mevcut oturumlar kapanır (aynı mekanizma şifre sıfırlamada da kullanılıyor).
    user.sessions_valid_from = now.replace(microsecond=0)
    cancelled = _cancel_upcoming_listings(db, user, now)
    participation_service.refresh_listings_of(db, user.id, now)
    decision = "ban" if permanent else "suspend"
    _resolve_user_reports(db, moderator, user, decision, reason, now)
    record_action(db, moderator, decision, "user", user.id, reason)
    db.commit()
    db.refresh(user)
    return SuspensionResult(user=user, cancelled_listings=cancelled)


@dataclass(frozen=True)
class SuspensionRow:
    user: User
    decided_by: User | None
    decided_at: datetime | None


def suspensions(db: Session, page: int, page_size: int) -> tuple[list[SuspensionRow], int]:
    """FR-50.3: banlı ve süresi dolmamış askıdaki hesaplar, en yeni karar önce. Karar veren ve
    zaman işlem kaydındaki son `suspend`/`ban` kaydından gelir (NFR-20); sorgu sayısı sabittir."""
    now = clock.now()
    restricted = and_(
        User.deleted_at.is_(None),
        or_(User.banned_at.is_not(None), User.suspended_until > now),
    )
    total = db.scalar(select(func.count()).select_from(User).where(restricted)) or 0

    latest = (
        select(
            ModeratorAction.target_id,
            ModeratorAction.moderator_id,
            ModeratorAction.created_at,
            func.row_number()
            .over(
                partition_by=ModeratorAction.target_id,
                order_by=(ModeratorAction.created_at.desc(), ModeratorAction.id.desc()),
            )
            .label("rank"),
        )
        .where(
            ModeratorAction.target_type == "user",
            ModeratorAction.action.in_(["suspend", "ban"]),
        )
        .subquery()
    )
    moderator = aliased(User)
    rows = db.execute(
        select(User, moderator, latest.c.created_at)
        .outerjoin(latest, and_(latest.c.target_id == User.id, latest.c.rank == 1))
        .outerjoin(moderator, moderator.id == latest.c.moderator_id)
        .where(restricted)
        .order_by(func.coalesce(latest.c.created_at, User.banned_at).desc().nulls_last(), User.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return [
        SuspensionRow(user=user, decided_by=decided_by, decided_at=decided_at)
        for user, decided_by, decided_at in rows
    ], total


def reinstate(db: Session, moderator: User, user_id: uuid.UUID, reason: str) -> None:
    user = users.get_by_id(db, user_id)
    if user is None:
        raise _not_found("user")
    if user.banned_at is not None:
        # Ban kalkınca kullanıcının kendi adresleri yeniden kullanılabilir.
        hashes = [email_fingerprint(user.email)]
        if user.student_email_hash is not None:
            hashes.append(user.student_email_hash)
        db.execute(delete(BannedEmail).where(BannedEmail.email_hash.in_(hashes)))
    was_restricted = is_suspended(user, clock.now())
    user.banned_at = None
    user.suspended_until = None
    user.suspension_reason = None
    if was_restricted:
        notices.notify(
            db,
            user.id,
            T.ACCOUNT_REINSTATED,
            "Your account was reinstated",
            "Your account is active again. You can sign in.",
        )
    record_action(db, moderator, "reinstate", "user", user.id, reason)
    db.commit()


# ───────── anahtar kelimeler (FR-46, US-41-S3) ─────────


def list_keywords(db: Session, page: int, page_size: int) -> tuple[list[ModerationKeyword], int]:
    total = db.scalar(select(func.count()).select_from(ModerationKeyword))
    items = db.scalars(
        select(ModerationKeyword)
        .order_by(ModerationKeyword.keyword)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return list(items), total


def add_keyword(db: Session, moderator: User, keyword: str, category: str) -> ModerationKeyword:
    normalized = normalize(keyword)
    if not normalized:
        raise field_error("keyword", "empty", "Enter a word or phrase.")
    if db.scalar(select(ModerationKeyword.id).where(ModerationKeyword.normalized == normalized)):
        raise ApiError(409, "ALREADY_EXISTS", "Keyword exists", "This keyword is already listed.")
    record = ModerationKeyword(
        id=uuid.uuid4(),
        keyword=keyword,
        normalized=normalized,
        category=category,
        created_at=clock.now(),
    )
    db.add(record)
    record_action(db, moderator, "keyword_add", "keyword", record.id, keyword)
    db.commit()
    return record


def remove_keyword(db: Session, moderator: User, keyword_id: uuid.UUID) -> None:
    record = db.get(ModerationKeyword, keyword_id)
    if record is None:
        raise _not_found("keyword")
    record_action(db, moderator, "keyword_remove", "keyword", record.id, record.keyword)
    db.delete(record)
    db.commit()


# ───────── vaka panosu (#170) ─────────

BOARD_CONTENT_TYPES = ("listing", "message")


def board_message_status(message: BoardMessage) -> str:
    """Moderatör görünümündeki durum: deleted > removed > hidden (incelemede) > visible."""
    if message.deleted_at is not None:
        return "deleted"
    if message.moderation_status == "removed":
        return "removed"
    if message.moderation_status == "under_review":
        return "hidden"
    return "visible"


def case_board(
    db: Session,
    moderator: User,
    case_id: uuid.UUID,
    after: uuid.UUID | None,
    limit: int,
) -> tuple[ModerationCaseRecord, Listing, list[BoardMessage], uuid.UUID | None]:
    """Açık bir vakanın ilan panosu, salt okunur: silinen ve gizlenen mesajlar dahil, eskiden
    yeniye; sayfalama normal pano ucuyla aynı (`after`, `limit`). Her başarılı çağrı işlem
    kaydına `view_board` olarak yazılır (NFR-20)."""
    case = db.get(ModerationCaseRecord, case_id)
    if case is None:
        raise _not_found("moderation case")
    if case.content_type not in BOARD_CONTENT_TYPES:
        raise ApiError(
            404,
            "NOT_FOUND",
            "No board",
            "This case is not about a listing or a board message, so it has no message board.",
        )
    if case.status != "open":
        raise ApiError(
            409,
            "CASE_CLOSED",
            "Case closed",
            "This case has been resolved; its board can be viewed only while the case is open.",
        )
    if case.content_type == "message":
        message = db.get(BoardMessage, case.content_id)
        listing = db.get(Listing, message.listing_id) if message else None
    else:
        listing = db.get(Listing, case.content_id)
    if listing is None:
        raise ApiError(404, "NOT_FOUND", "No board", "The listing of this case no longer exists.")

    query = (
        select(BoardMessage)
        .where(BoardMessage.listing_id == listing.id)
        .order_by(BoardMessage.created_at)
    )
    if after is not None:
        cursor = db.get(BoardMessage, after)
        if cursor is None or cursor.listing_id != listing.id:
            raise field_error("after", "unknown_message", "This message is not on this board.")
        query = query.where(BoardMessage.created_at > cursor.created_at)
    items = list(db.scalars(query.limit(limit + 1)))
    more = len(items) > limit
    items = items[:limit]

    record_action(db, moderator, "view_board", "listing", listing.id, f"case {case.id}")
    db.commit()
    return case, listing, items, (items[-1].id if more else None)


# ───────── işlem kaydı (NFR-20) ─────────


def audit_log(db: Session, page: int, page_size: int) -> tuple[list[ModeratorAction], int]:
    total = db.scalar(select(func.count()).select_from(ModeratorAction))
    items = db.scalars(
        select(ModeratorAction)
        .order_by(ModeratorAction.created_at.desc(), ModeratorAction.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return list(items), total
