"""İlan iş kuralları: oluşturma, görüntüleme, düzenleme ve iptal (WBS-6.1, #28).

Kapasite ve katılımcılarla ilgili kurallar participation_service'tedir (#34). Bildirim
(#42) gidecek yerler "bildirim" yorumlarıyla işaretli.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import ColumnElement, and_, case, literal
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import ApiError, field_error
from app.models.listing import (
    Audience,
    JoinMode,
    Listing,
    ListingStatus,
    ModerationStatus,
)
from app.models.user import User
from app.moderation import ContentRef, ContentType, ModerationService, Visibility
from app.repositories import listings as repo
from app.schemas.common import ISTANBUL
from app.schemas.listing import (
    CostInput,
    ListingCreateRequest,
    ListingUpdateRequest,
    LocationInput,
)
from app.services import club_service, min_participants, participation_service
from app.services import notification_service as notices
from app.services.geo import resolve_public_area

# FR-55 (Should): kullanıcı başına günde en fazla 5 yeni ilan (İstanbul günü).
DAILY_LISTING_LIMIT = 5
# FR-37: başlamasına 24 saatten az kala, onaylı katılımcısı olan ilanın iptali geç iptaldir.
LATE_CANCELLATION_WINDOW = timedelta(hours=24)

MAX_START_AHEAD = timedelta(days=365)
START_TOO_FAR_MESSAGE = "The start time can be at most one year from now."
START_IN_PAST_MESSAGE = "The start time must be in the future"


# ───────── hatalar ─────────


def _not_found() -> ApiError:
    return ApiError(
        404, "NOT_FOUND", "Not found", "This listing does not exist or is no longer available."
    )


def _not_organizer() -> ApiError:
    return ApiError(403, "FORBIDDEN", "Not allowed", "Only the organizer can change this listing.")


def _not_editable(detail: str) -> ApiError:
    return ApiError(409, "LISTING_NOT_EDITABLE", "Listing cannot be changed", detail)


# ───────── durum ve görünürlük ─────────


def taken_places(listing: Listing) -> int:
    """Organizatör + onaylı katılımcılar + aktif bekleme listesi teklifleri (FR-24)."""
    return participation_service.taken_places(listing, clock.now())


def _approved_participant_count(listing: Listing) -> int:
    return participation_service.approved_count(listing)


def effective_status(listing: Listing, now: datetime) -> ListingStatus:
    """Yanıtta gösterilen durum: moderasyon ve başlangıç saati saklanan durumu geçersiz kılar."""
    if listing.status in (ListingStatus.CANCELLED, ListingStatus.COMPLETED):
        return listing.status
    if listing.moderation_status is not ModerationStatus.VISIBLE:
        return ListingStatus.UNDER_REVIEW
    if listing.status in (ListingStatus.OPEN, ListingStatus.FULL) and now >= listing.start_time:
        return ListingStatus.STARTED
    return listing.status


def effective_status_sql(now: datetime) -> ColumnElement[ListingStatus]:
    """effective_status'un SQL biçimi; ikisi birlikte değişmeli."""
    status = Listing.status
    final = status.in_((ListingStatus.CANCELLED, ListingStatus.COMPLETED))
    hidden = Listing.moderation_status != ModerationStatus.VISIBLE
    started = and_(status.in_((ListingStatus.OPEN, ListingStatus.FULL)), Listing.start_time <= now)
    return case(
        (final, status),
        (hidden, literal(ListingStatus.UNDER_REVIEW, status.type)),
        (started, literal(ListingStatus.STARTED, status.type)),
        else_=status,
    )


def is_organizer(listing: Listing, user: User | None) -> bool:
    return user is not None and listing.organizer_id == user.id


def can_see_exact_location(listing: Listing, viewer: User | None) -> bool:
    """FR-13: tam nokta yalnızca organizatöre ve onaylı katılımcılara gösterilir; ayrılan veya
    çıkarılan kullanıcı artık göremez (US-12-S2, S5)."""
    return is_organizer(listing, viewer) or participation_service.is_approved_participant(
        listing, viewer
    )


def _is_visible_to(listing: Listing, viewer: User | None) -> bool:
    """FR-45: incelemedeki veya kaldırılmış ilanı yalnızca organizatör ve onaylılar görür."""
    if listing.moderation_status is ModerationStatus.VISIBLE:
        return listing.status is not ListingStatus.DRAFT or is_organizer(listing, viewer)
    if listing.moderation_status is ModerationStatus.REMOVED:
        return is_organizer(listing, viewer)  # US-31-S1: moderatörün kaldırdığı ilan
    return can_see_exact_location(listing, viewer)


def get_visible_listing(db: Session, listing_id: uuid.UUID, viewer: User | None) -> Listing:
    listing = repo.get(db, listing_id)
    if listing is None or not _is_visible_to(listing, viewer):
        raise _not_found()
    return listing


def _get_own_listing(db: Session, listing_id: uuid.UUID, user: User) -> Listing:
    listing = get_visible_listing(db, listing_id, user)
    if not is_organizer(listing, user):
        raise _not_organizer()
    return listing


# ───────── doğrulama yardımcıları ─────────


def _check_start_time(start_time: datetime, now: datetime) -> None:
    if start_time <= now:
        raise field_error("startTime", "start_time_in_past", START_IN_PAST_MESSAGE)
    # Yanlış yazılan yılı yakalar. Ayrıca 9999 yılının sonundaki bir başlangıç İstanbul saatine
    # çevrilemez ve ilanı gösteren her sayfa (Discover dahil) 500 verirdi.
    if start_time > now + MAX_START_AHEAD:
        raise field_error("startTime", "start_time_too_far", START_TOO_FAR_MESSAGE)


def _check_category(db: Session, category_id: uuid.UUID) -> None:
    if repo.get_category(db, category_id) is None:
        raise field_error("categoryId", "unknown_category", "Choose one of the categories.")


def _resolve_audience(
    db: Session,
    audience: Audience,
    university_id: uuid.UUID | None,
    club_id: uuid.UUID | None,
) -> uuid.UUID | None:
    """FR-09, FR-16: kitle ile üniversite/kulüp alanlarının uyumu. Saklanacak üniversiteyi döner."""
    if audience is Audience.CLUB_MEMBERS and club_id is None:
        raise field_error(
            "audience",
            "club_event_required",
            "Only official club events can be limited to club members.",
        )
    if audience is Audience.ONE_UNIVERSITY:
        if university_id is None:
            raise field_error(
                "restrictedUniversityId",
                "university_required",
                "Choose the university whose students can join.",
            )
        if repo.get_university(db, university_id) is None:
            raise field_error(
                "restrictedUniversityId", "unknown_university", "This university is not recognised."
            )
        return university_id
    if university_id is not None:
        raise field_error(
            "restrictedUniversityId",
            "university_not_allowed",
            "A university can only be chosen when the listing is limited to one university.",
        )
    return None


def _start_of_istanbul_day(now: datetime) -> datetime:
    local = now.astimezone(ISTANBUL)
    return local.replace(hour=0, minute=0, second=0, microsecond=0)


def _check_daily_limit(db: Session, user: User, now: datetime) -> None:
    created_today = repo.count_created_since(db, user.id, _start_of_istanbul_day(now))
    if created_today >= DAILY_LISTING_LIMIT:
        raise ApiError(
            429,
            "DAILY_LIMIT_REACHED",
            "Daily limit reached",
            f"You can publish at most {DAILY_LISTING_LIMIT} listings per day. "
            "You can publish again tomorrow.",
        )


def _apply_location(listing: Listing, location: LocationInput) -> None:
    area = resolve_public_area(location.lat, location.lng)
    listing.location_lat = location.lat
    listing.location_lng = location.lng
    listing.location_address = location.address
    listing.area_district = area.district
    listing.area_city = area.city
    listing.area_center_lat = area.center_lat
    listing.area_center_lng = area.center_lng


def _apply_cost(listing: Listing, cost: CostInput) -> None:
    listing.cost_type = cost.type
    listing.cost_amount = cost.amount_per_person


def _join_moderation_text(title: str, description: str, requirements: str | None) -> str:
    return "\n".join(part for part in (title, description, requirements) if part)


def moderation_text(listing: Listing) -> str:
    """Moderasyona gönderilen ilan metni (yalnızca kullanıcı metni, NFR-05.3)."""
    return _join_moderation_text(listing.title, listing.description, listing.requirements)


def mark_under_review(db: Session, listing: Listing, now: datetime | None = None) -> None:
    """FR-45: işaretlenen ilan incelemeye alınır ve keşiften çıkar; silinmez."""
    if listing.moderation_status is ModerationStatus.VISIBLE:
        notices.content_under_review(db, listing)  # FR-45
    listing.moderation_status = ModerationStatus.UNDER_REVIEW
    if now is not None:
        listing.updated_at = now


def _moderate(
    db: Session, moderation: ModerationService, listing: Listing, *, is_edit: bool
) -> None:
    """FR-44, FR-45: işaretlenen ilan incelemeye alınır ve keşiften çıkar; silinmez."""
    result = moderation.check(
        ContentRef(
            ContentType.LISTING,
            str(listing.id),
            moderation_text(listing),
            is_edit=is_edit,
            has_approved_participants=_approved_participant_count(listing) > 0,
        )
    )
    if result.visibility is not Visibility.PUBLIC:
        mark_under_review(db, listing)


# ───────── işlemler ─────────


def create_listing(
    db: Session, organizer: User, data: ListingCreateRequest, moderation: ModerationService
) -> Listing:
    """FR-10: ilanı yayımlar; yayımlayan organizatör olur (US-09, US-08, US-36, US-43)."""
    now = clock.now()
    _check_start_time(data.start_time, now)
    min_participants.check_create(data.min_participants, data.capacity, data.start_time, now)
    _check_daily_limit(db, organizer, now)
    _check_category(db, data.category_id)
    if data.club_id is not None:
        club_service.check_can_publish(db, data.club_id, organizer)
    university_id = _resolve_audience(
        db, data.audience, data.restricted_university_id, data.club_id
    )

    listing = Listing(
        id=uuid.uuid4(),
        organizer_id=organizer.id,
        category_id=data.category_id,
        title=data.title,
        description=data.description,
        requirements=data.requirements,
        start_time=data.start_time,
        duration_minutes=data.duration_minutes,
        capacity=data.capacity,
        min_participants=data.min_participants,
        difficulty=data.difficulty,
        join_mode=data.join_mode,
        audience=data.audience,
        restricted_university_id=university_id,
        club_id=data.club_id,
        status=ListingStatus.OPEN,
        moderation_status=ModerationStatus.VISIBLE,
        created_at=now,
        updated_at=now,
    )
    _apply_location(listing, data.location)
    _apply_cost(listing, data.cost)
    db.add(listing)
    _moderate(db, moderation, listing, is_edit=False)
    if data.club_id is not None:
        # Moderasyon (yapay zekâ çağrısı) sürerken yöneticilik kalkmış olabilir: üye satırı
        # kilitlenerek yeniden bakılır.
        club_service.check_can_publish(db, data.club_id, organizer, lock=True)

    db.commit()
    db.refresh(listing)
    return listing


@dataclass(frozen=True)
class UpdateResult:
    listing: Listing
    # FR-11: tarih, saat veya yer değiştiyse onaylı katılımcılara bildirim gider (#42).
    schedule_or_place_changed: bool


def _check_editable(listing: Listing, now: datetime) -> None:
    if listing.status in (ListingStatus.CANCELLED, ListingStatus.COMPLETED) or (
        listing.moderation_status is ModerationStatus.REMOVED
    ):
        raise _not_editable("This listing can no longer be changed.")
    if now >= listing.start_time:
        raise _not_editable("A listing can only be changed before it starts.")


_MAX_MODERATION_RETRIES = 2


def _listing_text_after_patch(listing: Listing, data: ListingUpdateRequest, sent: set[str]) -> str:
    return _join_moderation_text(
        data.title if "title" in sent else listing.title,
        data.description if "description" in sent else listing.description,
        data.requirements if "requirements" in sent else listing.requirements,
    )


def update_listing(
    db: Session,
    listing_id: uuid.UUID,
    user: User,
    data: ListingUpdateRequest,
    moderation: ModerationService,
) -> UpdateResult:
    """FR-11: organizatör ilanı başlayana kadar düzenleyebilir (US-10, US-03-S1).

    Yapay zekâ moderasyonu kilitsiz çalışır; ardından ilan satırı FOR NO KEY UPDATE ile
    kilitlenip tazelenir ve vaka / bekleyen yeniden kontrol kayıtları kilit altında yazılır
    (kilit sırası: listings → pending_moderation_checks, #112 review). Kilit öncesi başka bir
    PATCH metin alanlarından birini değiştirdiyse eski karar yazılmaz, birleşik son metin
    yeniden sınıflandırılır.
    """
    sent = data.model_fields_set
    text_fields_sent = bool(sent & {"title", "description", "requirements"})
    classified_text: str | None = None
    mod_decision = None

    for attempt in range(_MAX_MODERATION_RETRIES + 1):
        listing = _get_own_listing(db, listing_id, user)
        now = clock.now()
        _check_editable(listing, now)

        if "start_time" in sent:
            _check_start_time(data.start_time, now)
        if "category_id" in sent:
            _check_category(db, data.category_id)
        if "capacity" in sent and data.capacity < taken_places(listing):
            raise ApiError(
                409,
                "CAPACITY_BELOW_PARTICIPANTS",
                "Capacity too low",
                "The capacity cannot be lower than the number of approved participants.",
            )

        new_audience = listing.audience
        new_university_id = listing.restricted_university_id
        audience_changed = "audience" in sent or "restricted_university_id" in sent
        if audience_changed:
            new_audience = data.audience if "audience" in sent else listing.audience
            if "restricted_university_id" in sent:
                university_id = data.restricted_university_id
            elif new_audience is Audience.ONE_UNIVERSITY:
                university_id = listing.restricted_university_id
            else:
                # Kitle değişince eski üniversite kısıtı kendiliğinden kalkar.
                university_id = None
            if listing.club_id is not None and (
                (new_audience is Audience.CLUB_MEMBERS)
                != (listing.audience is Audience.CLUB_MEMBERS)
            ):
                # Sözleşme: kulüp üyelerine açık olma düzenlemeyle değişmez.
                raise field_error(
                    "audience",
                    "club_members_fixed",
                    "Whether an event is limited to club members cannot be changed "
                    "after publishing.",
                )
            new_university_id = _resolve_audience(db, new_audience, university_id, listing.club_id)

        if text_fields_sent:
            candidate_text = _listing_text_after_patch(listing, data, sent)
            if candidate_text != moderation_text(listing) and candidate_text != classified_text:
                mod_decision = moderation.classify(
                    ContentRef(
                        ContentType.LISTING,
                        str(listing.id),
                        candidate_text,
                        is_edit=True,
                        has_approved_participants=_approved_participant_count(listing) > 0,
                    )
                )
                classified_text = candidate_text

        # `of=Listing`: restricted_university outer join ile yüklendiği için PostgreSQL `of` olmadan
        # kilidi reddeder; `key_share=True` (FOR NO KEY UPDATE) bildirim/katılım FK kontrollerini
        # bekletmez.
        db.refresh(listing, with_for_update={"of": Listing, "key_share": True})
        _check_editable(listing, now)

        pre_apply_text = moderation_text(listing)
        post_lock_text = (
            _listing_text_after_patch(listing, data, sent) if text_fields_sent else pre_apply_text
        )
        text_actually_changed = post_lock_text != pre_apply_text

        if text_actually_changed and (mod_decision is None or post_lock_text != classified_text):
            if attempt < _MAX_MODERATION_RETRIES:
                # Eşzamanlı başka bir PATCH metin alanını değiştirdi: kilidi bırakıp güncel
                # birleşik metni kilitsiz sınıflandır ve yeniden dene (#124 review).
                db.rollback()
                continue
            # Üst üste yarışta son çare: kilit altında kesin metni sınıflandır ki eski karar
            # kaydedilmesin.
            mod_decision = moderation.classify(
                ContentRef(
                    ContentType.LISTING,
                    str(listing.id),
                    post_lock_text,
                    is_edit=True,
                    has_approved_participants=_approved_participant_count(listing) > 0,
                )
            )
            classified_text = post_lock_text
        break

    participation_service.refresh(listing, now)
    if "capacity" in sent and data.capacity < taken_places(listing):
        raise ApiError(
            409,
            "CAPACITY_BELOW_PARTICIPANTS",
            "Capacity too low",
            "The capacity cannot be lower than the number of approved participants.",
        )
    if sent & {"min_participants", "capacity"}:
        min_participants.check_update(
            listing,
            minimum_sent="min_participants" in sent,
            minimum=data.min_participants
            if "min_participants" in sent
            else listing.min_participants,
            capacity=data.capacity if "capacity" in sent else listing.capacity,
            start_time=data.start_time if "start_time" in sent else listing.start_time,
            now=now,
        )

    old_schedule = (listing.start_time, listing.duration_minutes)
    old_place = (listing.location_lat, listing.location_lng, listing.location_address)
    old_join_mode = listing.join_mode

    if audience_changed:
        listing.restricted_university_id = new_university_id
        listing.audience = new_audience

    for field in (
        "title",
        "category_id",
        "description",
        "start_time",
        "duration_minutes",
        "capacity",
        "min_participants",
        "difficulty",
        "requirements",
        "join_mode",
    ):
        if field in sent:
            setattr(listing, field, getattr(data, field))
    if "location" in sent:
        _apply_location(listing, data.location)
    if "cost" in sent:
        _apply_cost(listing, data.cost)
    opened = (
        "join_mode" in sent
        and data.join_mode is JoinMode.OPEN
        and old_join_mode is not JoinMode.OPEN
    )

    if text_actually_changed:
        assert mod_decision is not None
        mod_ref = ContentRef(
            ContentType.LISTING,
            str(listing.id),
            post_lock_text,
            is_edit=True,
            has_approved_participants=_approved_participant_count(listing) > 0,
        )
        result = moderation.record(mod_ref, mod_decision)
        if result.visibility is not Visibility.PUBLIC:
            mark_under_review(db, listing)

    changed = (listing.start_time, listing.duration_minutes) != old_schedule or (
        listing.location_lat,
        listing.location_lng,
        listing.location_address,
    ) != old_place
    if changed:
        # FR-11: onaylı katılımcılara bildirim; FR-26: onlar son dakika cezası almadan ayrılabilir.
        listing.schedule_changed_at = now
        notices.listing_changed(db, listing)
    # FR-23, US-36-S5: `open` moda geçince bekleyenler sırayla onaylanır; kapasite arttıysa
    # boş yerler bekleme listesine teklif edilir.
    participation_service.apply_listing_change(listing, now, opened=opened)
    listing.updated_at = now
    db.commit()
    db.refresh(listing)
    return UpdateResult(listing=listing, schedule_or_place_changed=changed)


@dataclass(frozen=True)
class CancelResult:
    listing: Listing
    late_cancellation: bool
    notified_users: int


def cancel_listing(
    db: Session, listing_id: uuid.UUID, user: User, reason: str | None
) -> CancelResult:
    """FR-12: organizatör ilanı başlamadan iptal edebilir (US-11)."""
    listing = _get_own_listing(db, listing_id, user)
    now = clock.now()
    if listing.status is ListingStatus.CANCELLED:
        raise _not_editable("This listing has already been cancelled.")
    if listing.status is ListingStatus.COMPLETED or (
        listing.moderation_status is ModerationStatus.REMOVED
    ):
        raise _not_editable("This listing can no longer be cancelled.")
    if now >= listing.start_time:
        raise _not_editable("A listing can only be cancelled before it starts.")

    late = (
        _approved_participant_count(listing) > 0
        and listing.start_time - now < LATE_CANCELLATION_WINDOW
    )
    notified = cancel_without_check(db, listing, now, reason)
    # FR-37.2: geç iptal güven puanında cezadır. Hesap silme ve askıdaki iptaller cezasızdır.
    listing.late_cancellation = late
    db.commit()
    db.refresh(listing)
    return CancelResult(listing=listing, late_cancellation=late, notified_users=notified)


def cancel_without_check(
    db: Session,
    listing: Listing,
    now: datetime,
    reason: str | None,
    *,
    too_few: int | None = None,
) -> int:
    """İlanı iptal eder; organizatör ve zaman kontrolü çağırana aittir (cancel_listing, hesap
    silme, en az katılımcı kuralı). Bildirimlerin (#42) tek yolu burasıdır. Commit çağırana
    aittir. `too_few`: services/min_participants'ın iptali (sayılan kişi, #171).

    Onaylı, bekleme listesindeki ve teklif almış kullanıcı sayısını döner (FR-12).
    """
    listing.status = ListingStatus.CANCELLED
    listing.cancelled_at = now
    listing.cancel_reason = reason or None
    listing.updated_at = now
    # FR-12: onaylı, bekleme listesindeki ve teklif almış kullanıcılara bildirim.
    return notices.listing_cancelled(db, listing, too_few)


def can_view(listing: Listing, viewer: User | None) -> bool:
    """İlan bu kullanıcıya gösterilebilir mi (moderasyon ve taslak kuralları, FR-45)."""
    return _is_visible_to(listing, viewer)
