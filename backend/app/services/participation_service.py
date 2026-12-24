"""Katılım istekleri, onay, bekleme listesi ve ayrılma (WBS-9.1, #34; FR-22 – FR-26, FR-09, FR-55).

Kapasite kuralı (FR-24): organizatör + onaylı katılımcılar + aktif bekleme listesi teklifleri
kapasiteyi hiçbir zaman aşmaz. Her değiştiren işlem önce ilan satırını kilitler
(`SELECT ... FOR UPDATE`), böylece son yerler için gelen istekler sırayla işlenir (NFR-12).

Zamana bağlı değişiklikler (süresi dolan teklif, başlangıçta bekleyen isteklerin düşmesi)
`refresh()` ile işlenir: her katılım işlemi bunu çağırır. Kimse ilana dokunmasa da ilerlemesi
için `refresh_due_listings()` periyodik olarak çağrılmalıdır (bildirimlerle, #42).

Askı ve ban (FR-50): etkinlik başladığında hâlâ askıda olacak kullanıcının isteği ve yeri
cezasız düşer, yer bekleme listesine teklif edilir. Askısı başlangıçtan önce bitecek kullanıcı
yerini ve sırasını korur, ama askıdayken cevap veremeyeceği için ona teklif yapılmaz. Kural
`refresh()` içindedir; ilanın tarihi veya askının süresi değişince de geçerli olur.

Her durum değişikliği ilgili kullanıcıya bildirim yazar (notification_service, FR-27); bildirim
ilanın veritabanı oturumuna eklenir ve değişiklikle aynı işlemde kaydedilir.
"""

import uuid
from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import ColumnElement, and_, func, or_, select
from sqlalchemy.orm import Session, object_session

from app.core import clock
from app.core.errors import ApiError
from app.models.club import ClubMember
from app.models.listing import Audience, JoinMode, Listing, ListingStatus, ModerationStatus
from app.models.participation import ACTIVE_STATUSES, JoinRequest, JoinRequestStatus
from app.models.user import User
from app.schemas.common import ISTANBUL
from app.services import notification_service as notices
from app.services import trust_service

S = JoinRequestStatus

# FR-25: teklif 2 saat geçerli; başlangıca 3 saatten az kaldıysa 30 dakika; en geç başlangıç.
OFFER_WINDOW = timedelta(hours=2)
SHORT_OFFER_WINDOW = timedelta(minutes=30)
SHORT_OFFER_THRESHOLD = timedelta(hours=3)
# FR-26: başlangıca 24 saatten az kala ayrılmak son dakika iptalidir.
LAST_MINUTE_WINDOW = timedelta(hours=24)
# FR-55 (Should): aynı anda en fazla 10 bekleyen istek, günde en fazla 30 istek.
MAX_PENDING_REQUESTS = 10
DAILY_REQUEST_LIMIT = 30
# Organizatörün reddettiği ya da çıkardığı kullanıcı aynı ilana yeniden istek gönderemez.
REFUSED_STATUSES = frozenset({S.REJECTED, S.REMOVED})


# ───────── hesaplar (yazmaz) ─────────


def offer_is_active(request: JoinRequest, now: datetime) -> bool:
    return request.status is S.OFFERED and request.offer_expires_at > now


def taken_places(listing: Listing, now: datetime) -> int:
    """Organizatör + onaylılar + süresi dolmamış teklifler (FR-24)."""
    return 1 + sum(
        1 for r in listing.join_requests if r.status is S.APPROVED or offer_is_active(r, now)
    )


def free_places(listing: Listing, now: datetime) -> int:
    return max(listing.capacity - taken_places(listing, now), 0)


def approved_count(listing: Listing) -> int:
    return sum(1 for r in listing.join_requests if r.status is S.APPROVED)


def request_of(listing: Listing, user: User | None) -> JoinRequest | None:
    if user is None:
        return None
    return next((r for r in listing.join_requests if r.applicant_id == user.id), None)


def is_approved_participant(listing: Listing, user: User | None) -> bool:
    request = request_of(listing, user)
    return request is not None and request.status is S.APPROVED


def has_started(listing: Listing, now: datetime) -> bool:
    return now >= listing.start_time


def effective_status(request: JoinRequest, now: datetime) -> JoinRequestStatus:
    """Henüz işlenmemiş zaman aşımlarını da hesaba katan durum (okuma uç noktaları için)."""
    if request.status in (S.PENDING, S.WAITLISTED, S.OFFERED) and has_started(request.listing, now):
        return S.EXPIRED
    if request.status is S.OFFERED and not offer_is_active(request, now):
        return S.EXPIRED
    return request.status


def waitlist_position(request: JoinRequest) -> int | None:
    if request.status is not S.WAITLISTED:
        return None
    waiting = [r for r in request.listing.join_requests if r.status is S.WAITLISTED]
    waiting.sort(key=lambda r: r.requested_at)
    return waiting.index(request) + 1


def offer_deadline(listing: Listing, now: datetime) -> datetime:
    window = (
        SHORT_OFFER_WINDOW if listing.start_time - now < SHORT_OFFER_THRESHOLD else OFFER_WINDOW
    )
    return min(now + window, listing.start_time)


# ───────── durum bakımı ─────────


def _set_status(request: JoinRequest, status: JoinRequestStatus, now: datetime) -> None:
    request.status = status
    request.updated_at = now
    if status is not S.OFFERED:
        request.offered_at = None
        request.offer_expires_at = None


def _db(listing: Listing) -> Session:
    """Bildirimlerin ekleneceği oturum: ilanın yüklendiği oturum."""
    return object_session(listing)


def _waitlist(listing: Listing) -> list[JoinRequest]:
    waiting = [r for r in listing.join_requests if r.status is S.WAITLISTED]
    return sorted(waiting, key=lambda r: r.requested_at)


def _sync_listing_status(listing: Listing, now: datetime) -> None:
    if listing.status in (ListingStatus.OPEN, ListingStatus.FULL):
        listing.status = (
            ListingStatus.FULL if free_places(listing, now) == 0 else ListingStatus.OPEN
        )


def _move_pending_to_waitlist_if_full(listing: Listing, now: datetime) -> None:
    """FR-24, US-19-S4: ilan dolunca bekleyen istekler sırayla bekleme listesine geçer."""
    if free_places(listing, now) > 0:
        return
    for request in sorted(listing.join_requests, key=lambda r: r.requested_at):
        if request.status is S.PENDING:
            _set_status(request, S.WAITLISTED, now)
            notices.request_waitlisted(_db(listing), listing, request)


def _apply_suspensions(listing: Listing, now: datetime) -> None:
    """FR-50: askıdaki katılımcılar (kural modülün başında). Son dakika iptali yazılmaz."""
    if listing.status not in (ListingStatus.OPEN, ListingStatus.FULL):
        return
    for request in listing.join_requests:
        if request.status not in ACTIVE_STATUSES:
            continue
        if request.applicant.is_suspended_at(listing.start_time):
            was_approved = request.status is S.APPROVED
            _set_status(request, S.WITHDRAWN, now)
            if was_approved:
                notices.participant_left(_db(listing), listing, request)
        elif request.status is S.OFFERED and request.applicant.is_suspended_at(now):
            _set_status(request, S.WAITLISTED, now)  # sırasını korur; teklif sıradakine geçer


def refresh(listing: Listing, now: datetime) -> None:
    """Zaman aşımlarını işler, boş yerleri bekleme listesine teklif eder. Commit çağırana aittir."""
    if has_started(listing, now):
        # US-18-S7, FR-25: başlangıçta bekleyen istekler ve teklifler düşer; yeni teklif yok.
        for request in listing.join_requests:
            if request.status in (S.PENDING, S.WAITLISTED, S.OFFERED):
                was_offered = request.status is S.OFFERED
                _set_status(request, S.EXPIRED, now)
                if was_offered:
                    notices.offer_expired(_db(listing), listing, request)
                else:
                    notices.request_expired(_db(listing), listing, request)  # US-18-S7
        return
    _apply_suspensions(listing, now)
    for request in listing.join_requests:
        if request.status is S.OFFERED and not offer_is_active(request, now):
            # US-20-S3: cevap verilmeyen teklif cezasız düşer.
            _set_status(request, S.EXPIRED, now)
            notices.offer_expired(_db(listing), listing, request)  # US-22-S5
    if listing.status in (ListingStatus.OPEN, ListingStatus.FULL):
        waiting = [r for r in _waitlist(listing) if not r.applicant.is_suspended_at(now)]
        while waiting and free_places(listing, now) > 0:
            # US-20-S2, S6: yer, bekleme listesindeki ilk kişiye teklif edilir ve ayrılır.
            request = waiting.pop(0)
            _set_status(request, S.OFFERED, now)
            request.offered_at = now
            request.offer_expires_at = offer_deadline(listing, now)
            notices.offer_made(_db(listing), listing, request)
    _sync_listing_status(listing, now)


def apply_listing_change(listing: Listing, now: datetime, *, opened: bool) -> None:
    """İlan düzenlendikten sonra: `open` moda geçildiyse bekleyenler sırayla onaylanır
    (FR-23, US-36-S5); kapasite arttıysa boş yerler bekleme listesine teklif edilir."""
    if opened:
        _apply_suspensions(listing, now)
        for request in sorted(listing.join_requests, key=lambda r: r.requested_at):
            if request.status is S.PENDING and free_places(listing, now) > 0:
                _approve(request, now, promoted=False)
                notices.request_approved(_db(listing), listing, request)
        _move_pending_to_waitlist_if_full(listing, now)
    refresh(listing, now)


def refresh_due_listings(db: Session, now: datetime) -> int:
    """Süresi dolmuş teklifi olan veya başlamış ama bekleyen isteği olan ilanları işler. Boş yeri
    varken bekleme listesinde biri olan ilanlar da işlenir: askısı biten kullanıcıya teklif yapılır.
    Başlangıçta askıda olacak kullanıcının yeri de düşer (askıyla aynı anda gelen istek gibi).

    Arka plan görevi çağırır (services/jobs.py). İşlenen ilan sayısını döner.
    """
    due = db.scalars(
        select(JoinRequest.listing_id)
        .join(Listing, Listing.id == JoinRequest.listing_id)
        .join(User, User.id == JoinRequest.applicant_id)
        .where(
            or_(
                (JoinRequest.status == S.OFFERED) & (JoinRequest.offer_expires_at <= now),
                (JoinRequest.status.in_([S.PENDING, S.WAITLISTED, S.OFFERED]))
                & (Listing.start_time <= now),
                (JoinRequest.status == S.WAITLISTED)
                & (Listing.status == ListingStatus.OPEN)
                & User.banned_at.is_(None)
                & or_(User.suspended_until.is_(None), User.suspended_until <= now),
                JoinRequest.status.in_(ACTIVE_STATUSES)
                & Listing.status.in_([ListingStatus.OPEN, ListingStatus.FULL])
                & (Listing.start_time > now)
                & or_(User.banned_at.is_not(None), User.suspended_until > Listing.start_time),
            )
        )
        .distinct()
    ).all()
    for listing_id in due:
        listing = _lock_listing(db, listing_id)
        if listing is not None:
            refresh(listing, now)
            db.commit()
    return len(due)


# ───────── hatalar ─────────


def _not_found(what: str = "listing") -> ApiError:
    return ApiError(404, "NOT_FOUND", "Not found", f"This {what} does not exist.")


def _invalid_state(detail: str) -> ApiError:
    return ApiError(409, "INVALID_REQUEST_STATE", "Not possible now", detail)


def _not_joinable(detail: str) -> ApiError:
    return ApiError(409, "LISTING_NOT_JOINABLE", "Listing not joinable", detail)


def _forbidden(detail: str) -> ApiError:
    return ApiError(403, "FORBIDDEN", "Not allowed", detail)


# ───────── yükleme ve kilit ─────────


def _lock_listing(db: Session, listing_id: uuid.UUID) -> Listing | None:
    """İlan satırını kilitler (PostgreSQL'de FOR UPDATE) ve isteklerini tazeler."""
    return db.scalar(
        select(Listing)
        .where(Listing.id == listing_id)
        .with_for_update(of=Listing)
        .execution_options(populate_existing=True)
    )


def _load_request(db: Session, request_id: uuid.UUID) -> tuple[JoinRequest, Listing]:
    listing_id = db.scalar(select(JoinRequest.listing_id).where(JoinRequest.id == request_id))
    if listing_id is None:
        raise _not_found("join request")
    listing = _lock_listing(db, listing_id)
    request = next(r for r in listing.join_requests if r.id == request_id)
    return request, listing


def _visible_listing(db: Session, listing_id: uuid.UUID) -> Listing:
    listing = _lock_listing(db, listing_id)
    if listing is None or listing.moderation_status is not ModerationStatus.VISIBLE:
        raise _not_found()
    return listing


# ───────── işlemler ─────────


def _start_of_istanbul_day(now: datetime) -> datetime:
    return now.astimezone(ISTANBUL).replace(hour=0, minute=0, second=0, microsecond=0)


def _check_pending_limit(db: Session, user: User) -> None:
    """FR-55.1, US-43-S1, S3: yalnızca bekleyen (pending) istekler sayılır ve sınır yalnızca
    yeni istek de bekleyen olacaksa uygulanır (açık ilanda onay veya bekleme listesi değil)."""
    pending = db.scalar(
        select(func.count())
        .select_from(JoinRequest)
        .where(JoinRequest.applicant_id == user.id, JoinRequest.status == S.PENDING)
    )
    if pending >= MAX_PENDING_REQUESTS:
        raise ApiError(
            429,
            "RATE_LIMITED",
            "Too many pending requests",
            f"You already have {MAX_PENDING_REQUESTS} pending requests. Wait for answers first.",
        )


def _check_daily_limit(db: Session, user: User, now: datetime) -> None:
    """FR-55.2, US-43-S4: günde en fazla 30 istek (İstanbul günü)."""
    today = db.scalar(
        select(func.count())
        .select_from(JoinRequest)
        .where(
            JoinRequest.applicant_id == user.id,
            JoinRequest.requested_at >= _start_of_istanbul_day(now),
        )
    )
    if today >= DAILY_REQUEST_LIMIT:
        raise ApiError(
            429,
            "RATE_LIMITED",
            "Daily limit reached",
            f"You can send at most {DAILY_REQUEST_LIMIT} join requests per day. "
            "Try again tomorrow.",
        )


def member_club_ids(db: Session, user_id: uuid.UUID) -> frozenset[uuid.UUID]:
    """Kullanıcının üyesi olduğu kulüpler (yönetici dahil)."""
    return frozenset(db.scalars(select(ClubMember.club_id).where(ClubMember.user_id == user_id)))


# Kitle kuralı (FR-09, FR-16) iki biçimde: tek ilan için Python (katılım isteği) ve ilan listeleri
# için SQL (öneriler, ileride keşif). İkisi birlikte değişmeli; aynı sonucu verdikleri
# tests/backend/recommendations_api/test_eligibility_rules.py'de denetlenir.


def audience_allows(listing: Listing, user: User, club_ids: Collection[uuid.UUID]) -> bool:
    """Kullanıcı bu ilanın kitlesinde mi: doğrulanmış öğrenci, tek üniversite, kulüp üyesi."""
    if listing.audience is Audience.VERIFIED_STUDENTS:
        return user.verified_university_id is not None
    if listing.audience is Audience.ONE_UNIVERSITY:
        return (
            user.verified_university_id is not None
            and user.verified_university_id == listing.restricted_university_id
        )
    if listing.audience is Audience.CLUB_MEMBERS:
        return listing.club_id is not None and listing.club_id in club_ids
    return True


def audience_condition(user: User, club_ids: Collection[uuid.UUID]) -> ColumnElement[bool]:
    """audience_allows'un SQL biçimi."""
    allowed = [Listing.audience == Audience.EVERYONE]
    if user.verified_university_id is not None:
        allowed.append(Listing.audience == Audience.VERIFIED_STUDENTS)
        allowed.append(
            and_(
                Listing.audience == Audience.ONE_UNIVERSITY,
                Listing.restricted_university_id == user.verified_university_id,
            )
        )
    if club_ids:
        allowed.append(
            and_(Listing.audience == Audience.CLUB_MEMBERS, Listing.club_id.in_(club_ids))
        )
    return or_(*allowed)


def joinable_conditions(
    user: User, now: datetime, club_ids: Collection[uuid.UUID]
) -> list[ColumnElement[bool]]:
    """create_request'in kontrollerinin SQL biçimi: kullanıcının şu an istek gönderebileceği
    ilanlar. Görünür, açık ya da dolu (bekleme listesi), başlamamış, kendi ilanı değil, aktif ya da
    reddedilmiş isteği yok ve kitlesinde."""
    has_request = (
        select(JoinRequest.id)
        .where(
            JoinRequest.listing_id == Listing.id,
            JoinRequest.applicant_id == user.id,
            JoinRequest.status.in_(ACTIVE_STATUSES | REFUSED_STATUSES),
        )
        .exists()
    )
    return [
        Listing.moderation_status == ModerationStatus.VISIBLE,
        Listing.status.in_((ListingStatus.OPEN, ListingStatus.FULL)),
        Listing.start_time > now,
        Listing.organizer_id != user.id,
        ~has_request,
        audience_condition(user, club_ids),
        trust_service.no_block_with_organizer(user.id),  # FR-38.2
    ]


def _check_restriction(listing: Listing, user: User, club_ids: Collection[uuid.UUID]) -> None:
    """FR-09, US-08-S1, S2: kısıtlı ilanlara yalnızca uygun doğrulanmış öğrenciler; FR-16: kulüp
    üyelerine açık resmi etkinliğe yalnızca kulübün üyeleri katılabilir."""
    if audience_allows(listing, user, club_ids):
        return
    if listing.audience is Audience.VERIFIED_STUDENTS:
        detail = (
            "This activity is only open to verified students. Verify your university email "
            "address first."
        )
    elif listing.audience is Audience.ONE_UNIVERSITY:
        name = listing.restricted_university.name if listing.restricted_university else "one"
        detail = f"This activity is only open to verified students of {name}."
    else:
        detail = "This activity is only open to members of the club."
    raise ApiError(403, "RESTRICTED_LISTING", "Listing restricted", detail)


def _next_queue_time(listing: Listing, request: JoinRequest, now: datetime) -> datetime:
    """Bekleme listesi sırası kesin olsun diye her istek, ilandaki son istekten sonraki bir anı
    alır (FR-24). İlan satırı kilitli olduğu için iki istek aynı anı alamaz."""
    others = [r.requested_at for r in listing.join_requests if r is not request and r.requested_at]
    latest = max(others, default=None)
    if latest is not None and latest >= now:
        return latest + timedelta(microseconds=1)
    return now


def _approve(request: JoinRequest, now: datetime, *, promoted: bool) -> None:
    _set_status(request, S.APPROVED, now)
    request.approved_at = now
    request.decided_at = now
    request.promoted_from_waitlist = promoted


def create_request(
    db: Session, listing_id: uuid.UUID, user: User, message: str | None
) -> JoinRequest:
    """FR-22 – FR-24: sonuç, katılım moduna ve boş yerlere bağlıdır (US-18, US-36)."""
    now = clock.now()
    listing = _visible_listing(db, listing_id)
    refresh(listing, now)
    if listing.organizer_id == user.id:
        raise ApiError(409, "OWN_LISTING", "Own listing", "You cannot join your own activity.")
    if listing.status not in (ListingStatus.OPEN, ListingStatus.FULL) or has_started(listing, now):
        db.commit()
        raise _not_joinable("This activity has started or no longer accepts requests.")

    existing = request_of(listing, user)
    if existing is not None and existing.status in ACTIVE_STATUSES:
        raise ApiError(
            409,
            "ALREADY_REQUESTED",
            "Already requested",
            f"You have already sent a request to this activity (status: {existing.status}).",
        )
    if existing is not None and existing.status in REFUSED_STATUSES:
        raise ApiError(
            409,
            "PREVIOUSLY_REJECTED",
            "Request not possible",
            "The organizer declined your participation in this activity.",
        )
    clubs = member_club_ids(db, user.id) if listing.audience is Audience.CLUB_MEMBERS else ()
    _check_restriction(listing, user, clubs)
    if trust_service.blocked_between(db, user.id, listing.organizer_id):
        raise ApiError(  # FR-38.2, US-40-S2
            403,
            "BLOCKED",
            "Request not possible",
            "You cannot join this activity because one of you blocked the other.",
        )
    _check_daily_limit(db, user, now)
    if free_places(listing, now) > 0 and listing.join_mode is not JoinMode.OPEN:
        _check_pending_limit(db, user)  # yeni istek bekleyen olacak

    if existing is None:
        request = JoinRequest(id=uuid.uuid4(), applicant=user, created_at=now)
        listing.join_requests.append(request)
    else:  # Geri çekilmiş veya süresi dolmuş istek yeniden gönderiliyor: sıranın sonuna geçer.
        request = existing
        request.approved_at = None
        request.decided_at = None
        request.reason = None
        request.promoted_from_waitlist = False
    request.message = message
    request.requested_at = _next_queue_time(listing, request, now)

    if free_places(listing, now) == 0:
        _set_status(request, S.WAITLISTED, now)  # US-20-S1, US-36-S3, US-20-S7
    elif listing.join_mode is JoinMode.OPEN:
        _approve(request, now, promoted=False)  # US-36-S2
        _move_pending_to_waitlist_if_full(listing, now)
    else:
        _set_status(request, S.PENDING, now)  # US-18-S1, US-36-S4
    _sync_listing_status(listing, now)
    if request.status in (S.PENDING, S.APPROVED):
        notices.request_received(db, listing, request)  # organizatöre
    db.commit()
    db.refresh(request)
    return request


def _organizer_request(
    db: Session, request_id: uuid.UUID, user: User
) -> tuple[JoinRequest, Listing]:
    request, listing = _load_request(db, request_id)
    if listing.organizer_id != user.id:
        raise _forbidden("Only the organizer can decide on join requests.")
    return request, listing


def _applicant_request(
    db: Session, request_id: uuid.UUID, user: User
) -> tuple[JoinRequest, Listing]:
    request, listing = _load_request(db, request_id)
    if request.applicant_id != user.id:
        raise _forbidden("This is not your join request.")
    return request, listing


def approve(db: Session, request_id: uuid.UUID, user: User) -> JoinRequest:
    """FR-23, FR-24, US-19-S1, S3, S4."""
    now = clock.now()
    request, listing = _organizer_request(db, request_id, user)
    refresh(listing, now)
    if request.status is not S.PENDING:
        db.commit()
        raise _invalid_state(f"Only pending requests can be approved (status: {request.status}).")
    if free_places(listing, now) == 0:
        # Sözleşme: son yer bu arada dolduysa istek bekleme listesine alınır.
        _set_status(request, S.WAITLISTED, now)
        notices.request_waitlisted(db, listing, request)
        _sync_listing_status(listing, now)
        db.commit()
        raise ApiError(
            409,
            "LISTING_FULL",
            "Listing full",
            "There are no free places. The request has been moved to the waitlist.",
        )
    _approve(request, now, promoted=False)
    notices.request_approved(db, listing, request)  # US-19-S1
    _move_pending_to_waitlist_if_full(listing, now)
    _sync_listing_status(listing, now)
    db.commit()
    db.refresh(request)
    return request


def reject(db: Session, request_id: uuid.UUID, user: User, reason: str | None) -> JoinRequest:
    """FR-23, US-19-S2: reddedilen kullanıcı bu ilana yeniden istek gönderemez (US-18-S6)."""
    now = clock.now()
    request, listing = _organizer_request(db, request_id, user)
    refresh(listing, now)
    if request.status not in (S.PENDING, S.WAITLISTED):
        db.commit()
        raise _invalid_state(
            f"Only pending or waitlisted requests can be rejected (status: {request.status})."
        )
    _set_status(request, S.REJECTED, now)
    notices.request_rejected(db, listing, request)  # US-19-S2
    request.decided_at = now
    request.reason = reason
    db.commit()
    db.refresh(request)
    return request


def remove(db: Session, request_id: uuid.UUID, user: User, reason: str | None) -> JoinRequest:
    """FR-25: organizatör onaylı katılımcıyı başlangıçtan önce çıkarır; yer teklif edilir."""
    now = clock.now()
    request, listing = _organizer_request(db, request_id, user)
    refresh(listing, now)
    if request.status is not S.APPROVED:
        db.commit()
        raise _invalid_state("Only approved participants can be removed.")
    if has_started(listing, now):
        raise _invalid_state("Participants can only be removed before the activity starts.")
    _set_status(request, S.REMOVED, now)  # tam konumu artık göremez (FR-13)
    notices.participant_removed(db, listing, request)
    request.decided_at = now
    request.reason = reason
    refresh(listing, now)
    db.commit()
    db.refresh(request)
    return request


def remove_for_moderation(
    db: Session, listing: Listing, user: User, now: datetime
) -> JoinRequest | None:
    """Üst üste işaretlenen pano mesajlarında onaylı katılımcıyı etkinlikten çıkarır.

    İlan satırı çağıran tarafından zaten kilitlenmiş olmalıdır; commit çağırana aittir.
    Organizatör kendi etkinliğinden çıkarılmaz (`None` döner). Başlamamış etkinlikte boşalan
    yer bekleme listesine teklif edilir.
    """
    if listing.organizer_id == user.id:
        return None
    request = request_of(listing, user)
    if request is None or request.status is not S.APPROVED:
        return None
    _set_status(request, S.REMOVED, now)
    request.decided_at = now
    request.reason = "Removed automatically after repeated flagged messages."
    notices.participant_removed_for_moderation(db, listing, request)
    refresh(listing, now)
    return request


def _is_last_minute(request: JoinRequest, listing: Listing, now: datetime) -> bool:
    """FR-26: 24 saatten az kala ayrılmak son dakika iptalidir; iki istisna vardır."""
    if listing.start_time - now >= LAST_MINUTE_WINDOW:
        return False
    late_promotion = request.promoted_from_waitlist and (
        listing.start_time - request.approved_at < LAST_MINUTE_WINDOW
    )
    plan_changed = (
        listing.schedule_changed_at is not None
        and request.approved_at is not None
        and listing.schedule_changed_at > request.approved_at
    )
    return not (late_promotion or plan_changed)


@dataclass(frozen=True)
class WithdrawResult:
    request: JoinRequest
    last_minute_cancellation: bool


def withdraw(db: Session, request_id: uuid.UUID, user: User) -> WithdrawResult:
    """FR-26, US-21: isteği geri çekme veya ayrılma; boşalan yer bekleme listesine teklif edilir."""
    now = clock.now()
    request, listing = _applicant_request(db, request_id, user)
    refresh(listing, now)
    if request.status not in ACTIVE_STATUSES:
        db.commit()
        raise _invalid_state(f"This request cannot be withdrawn (status: {request.status}).")
    if listing.status in (ListingStatus.CANCELLED, ListingStatus.COMPLETED) or (
        listing.moderation_status is ModerationStatus.REMOVED
    ):
        # İptal edilmiş ilandan "ayrılmak" katılımcıya ceza yazmamalı (FR-26).
        raise _not_joinable("This activity has been cancelled or is no longer available.")
    if has_started(listing, now):
        raise _invalid_state("You can only leave before the activity starts.")
    was_approved = request.status is S.APPROVED
    last_minute = was_approved and _is_last_minute(request, listing, now)
    _set_status(request, S.WITHDRAWN, now)
    if was_approved:
        notices.participant_left(db, listing, request)  # US-21-S1: organizatöre
    # Önceki son dakika iptali kaydı silinmez (yeniden katılıp ayrılınca kaybolmasın, FR-37).
    request.last_minute_cancellation = request.last_minute_cancellation or last_minute
    if last_minute and request.last_minute_cancelled_at is None:
        request.last_minute_cancelled_at = now  # "Often cancels" rozeti (FR-54)
    refresh(listing, now)  # US-21-S1: yer bekleme listesindeki ilk kişiye teklif edilir
    db.commit()
    db.refresh(request)
    return WithdrawResult(request=request, last_minute_cancellation=last_minute)


def accept_offer(db: Session, request_id: uuid.UUID, user: User) -> JoinRequest:
    """FR-25, US-20-S2, S9: yer ayrılmış olduğu için süre içinde onay her zaman başarılıdır."""
    now = clock.now()
    request, listing = _applicant_request(db, request_id, user)
    refresh(listing, now)
    if request.status is S.EXPIRED:
        db.commit()
        raise ApiError(409, "OFFER_EXPIRED", "Offer expired", "The deadline of this offer passed.")
    if request.status is not S.OFFERED:
        raise _invalid_state(f"There is no open offer for this request (status: {request.status}).")
    _approve(request, now, promoted=True)
    _sync_listing_status(listing, now)
    db.commit()
    db.refresh(request)
    return request


def decline_offer(db: Session, request_id: uuid.UUID, user: User) -> JoinRequest:
    """FR-25, US-20-S4: cezasız; yer sıradaki kişiye teklif edilir."""
    now = clock.now()
    request, listing = _applicant_request(db, request_id, user)
    refresh(listing, now)
    if request.status is not S.OFFERED:
        db.commit()
        raise _invalid_state(f"There is no open offer for this request (status: {request.status}).")
    _set_status(request, S.WITHDRAWN, now)
    refresh(listing, now)
    db.commit()
    db.refresh(request)
    return request


# ───────── listeler ─────────


def requests_for_listing(
    db: Session, listing_id: uuid.UUID, user: User, statuses: list[JoinRequestStatus] | None
) -> list[JoinRequest]:
    """FR-23: organizatör, isteklerini alınma sırasına (bekleme listesi sırası) göre görür."""
    now = clock.now()
    listing = _lock_listing(db, listing_id)
    if listing is None:
        raise _not_found()
    if listing.organizer_id != user.id:
        raise _forbidden("Only the organizer can see the join requests of this listing.")
    refresh(listing, now)
    db.commit()
    items = sorted(listing.join_requests, key=lambda r: r.requested_at)
    return [r for r in items if not statuses or r.status in statuses]


def my_requests(
    db: Session, user: User, statuses: list[JoinRequestStatus] | None, upcoming_only: bool
) -> list[JoinRequest]:
    now = clock.now()
    query = (
        select(JoinRequest)
        .join(Listing, Listing.id == JoinRequest.listing_id)
        .where(JoinRequest.applicant_id == user.id)
        .order_by(Listing.start_time, JoinRequest.requested_at)
    )
    if upcoming_only:
        query = query.where(Listing.start_time > now)
    items = list(db.scalars(query))
    return [r for r in items if not statuses or effective_status(r, now) in statuses]


def participants(
    db: Session, listing_id: uuid.UUID, user: User
) -> tuple[Listing, list[JoinRequest]]:
    """FR-30, FR-53: organizatör ve onaylı katılımcılar listeyi görür."""
    listing = db.get(Listing, listing_id)
    if listing is None:
        raise _not_found()
    if listing.organizer_id != user.id and not is_approved_participant(listing, user):
        raise _forbidden("Only the organizer and approved participants can see this list.")
    approved = [r for r in listing.join_requests if r.status is S.APPROVED]
    return listing, sorted(approved, key=lambda r: r.approved_at)


def lock_listing(db: Session, listing_id: uuid.UUID) -> Listing | None:
    """Diğer modüller için: ilan satırını kilitleyerek yükler (ör. mesaj sırası, #45)."""
    return _lock_listing(db, listing_id)


def withdraw_all_for_user(db: Session, user_id: uuid.UUID, now: datetime) -> int:
    """Hesap silme (FR-06.3, US-06-S4): kullanıcının aktif istekleri ve katılımları cezasız
    geri çekilir; boşalan yer bekleme listesindeki ilk kişiye teklif edilir. Başlamış etkinlikteki
    onaylı katılım geçmiş kaydıdır (yoklama, FR-06.6 puanlar) ve kalır.

    Her ilan satırı kilitlenir (FR-24). Commit çağırana aittir. Geri çekilen istek sayısını döner.
    """
    listing_ids = db.scalars(
        select(JoinRequest.listing_id)
        .join(Listing, Listing.id == JoinRequest.listing_id)
        .where(
            JoinRequest.applicant_id == user_id,
            JoinRequest.status.in_(ACTIVE_STATUSES),
            or_(JoinRequest.status != S.APPROVED, Listing.start_time > now),
        )
        .order_by(JoinRequest.listing_id)
    ).all()
    for listing_id in listing_ids:
        listing = _lock_listing(db, listing_id)
        request = next(r for r in listing.join_requests if r.applicant_id == user_id)
        if request.status in ACTIVE_STATUSES:
            _set_status(request, S.WITHDRAWN, now)  # son dakika iptali yazılmaz
        refresh(listing, now)
    return len(listing_ids)


def withdraw_from_club_events(
    db: Session, club_id: uuid.UUID, user_id: uuid.UUID, now: datetime
) -> None:
    """Kulüpten ayrılan veya çıkarılan üye (FR-16.2, US-14-S3): kulübün yalnızca üyelere açık
    yaklaşan etkinliklerindeki cevaplanmamış istekleri, bekleme listesi sırası ve teklifleri
    cezasız düşer. Onaylanmış katılımı kalır; organizatör isterse çıkarabilir.

    İlan satırları aynı sırayla kilitlenir. Kulüp üyeliği, bu kilitler alındıktan sonra silinmeli:
    o sırada gelen katılım isteği kilitte bekler ve üyeliğin silindiğini görür. Commit çağırana
    aittir.
    """
    listing_ids = db.scalars(
        select(Listing.id)
        .where(
            Listing.club_id == club_id,
            Listing.audience == Audience.CLUB_MEMBERS,
            Listing.status.in_((ListingStatus.OPEN, ListingStatus.FULL)),
            Listing.start_time > now,
        )
        .order_by(Listing.id)
    ).all()
    for listing_id in listing_ids:
        listing = _lock_listing(db, listing_id)
        request = next((r for r in listing.join_requests if r.applicant_id == user_id), None)
        if request is not None and request.status in (S.PENDING, S.WAITLISTED, S.OFFERED):
            _set_status(request, S.WITHDRAWN, now)
            refresh(listing, now)


def refresh_listings_of(db: Session, user_id: uuid.UUID, now: datetime) -> None:
    """Askıya almada (FR-50): kullanıcının yaklaşan etkinliklerine askı kuralını uygular.

    Her ilan satırı, kilitlenme olmasın diye aynı sırayla kilitlenir. Commit çağırana aittir.
    """
    listing_ids = db.scalars(
        select(JoinRequest.listing_id)
        .join(Listing, Listing.id == JoinRequest.listing_id)
        .where(
            JoinRequest.applicant_id == user_id,
            JoinRequest.status.in_(ACTIVE_STATUSES),
            Listing.start_time > now,
        )
        .order_by(JoinRequest.listing_id)
    ).all()
    for listing_id in listing_ids:
        refresh(_lock_listing(db, listing_id), now)
