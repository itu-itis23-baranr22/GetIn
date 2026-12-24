"""Bildirimler (WBS-9.2, #42; FR-27 – FR-29, US-22, US-38).

* `notify()` uygulama içi bildirimi yazar; commit çağırana aittir. Böylece bildirim, onu
  doğuran değişiklikle aynı işlemde kaydedilir: değişiklik geri alınırsa bildirim de oluşmaz.
* Başka bir kullanıcının adı metne yazılmaz, `actor_id` verilir (FR-06.1). Metin adın devamı
  olarak yazılır (`joined "Yürüyüş".`); ad okunurken eklenir (Notification.text).
* Metinler İngilizcedir (NFR-10.2); ilan ve kulüp adları kullanıcının yazdığı gibi kalır.
* Push "outbox" düzeniyle gönderilir: `deliver_pending_pushes()` bekleyen bildirimleri
  kayıtlı cihazlara yollar; hata olursa artan aralıklarla yeniden dener (US-22-S4).
  Kullanıcının kapattığı türlerde push gönderilmez, uygulama içi bildirim yine oluşur (US-38).
* `send_reminders()` onaylı katılımcılara başlangıçtan 24 ve 2 saat önce hatırlatır (FR-29).
"""

import uuid
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import ApiError
from app.models.listing import Listing, ListingStatus, ModerationStatus
from app.models.notification import (
    GROUP_OF,
    NOTIFICATION_GROUPS,
    DisabledPushType,
    Notification,
    NotificationGroup,
    NotificationType,
    PushDelivery,
    PushStatus,
    PushToken,
)
from app.models.participation import JoinRequest, JoinRequestStatus
from app.models.user import User
from app.schemas.common import ISTANBUL
from app.services.expo_delivery import MAX_PUSH_ATTEMPTS, PUSH_RETRY_BASE, deliver_expo_pushes
from app.services.push import ExpoPushSender, PushMessage, PushSender

T = NotificationType

# US-22-S4: başarısız push 5 kez, 1-2-4-8-16 dakika arayla yeniden denenir.

# FR-29: başlangıçtan 24 ve 2 saat önce hatırlatma. En kısa süre önce gelir: pencereler iç içe
# olduğu için ilana yalnızca içinde bulunduğu en dar pencerenin hatırlatması gider.
REMINDERS = ((timedelta(hours=2), "2h"), (timedelta(hours=24), "24h"))


# ───────── bildirim yazma ─────────


def notify(
    db: Session,
    user_id: uuid.UUID,
    type: NotificationType,
    title: str,
    body: str,
    *,
    listing_id: uuid.UUID | None = None,
    join_request_id: uuid.UUID | None = None,
    club_id: uuid.UUID | None = None,
    actor_id: uuid.UUID | None = None,
    dedup_key: str | None = None,
) -> Notification | None:
    # Bildirimin bağlandığı ilan ve istek aynı işlemde yeni eklenmiş olabilir; ilişki tanımı
    # olmadığı için SQLAlchemy sırayı bilmez. Önce onlar yazılsın (yabancı anahtarlar).
    db.flush()
    # FR-06.1: silinmiş hesaba bildirim yazılmaz (ör. geçmiş etkinliğin panosundaki yeni mesaj).
    recipient = db.get(User, user_id)
    if recipient is None or recipient.is_deleted:
        return None
    now = clock.now()
    notification = Notification(
        id=uuid.uuid4(),
        user_id=user_id,
        type=type.value,
        title=title,
        body=body,
        listing_id=listing_id,
        join_request_id=join_request_id,
        club_id=club_id,
        actor_id=actor_id,
        dedup_key=dedup_key,
        push_status=PushStatus.PENDING.value,
        push_attempts=0,
        push_next_attempt_at=now,
        created_at=now,
    )
    db.add(notification)
    return notification


_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def format_time(moment: datetime) -> str:
    """Bildirim metinlerindeki zaman, İstanbul saatiyle ve İngilizce (NFR-10.2):
    "12 Dec 2026, 09:00". Ay adı elle yazılır; `strftime("%b")` sunucunun yerel ayarına bağlıdır."""
    local = moment.astimezone(ISTANBUL)
    return f"{local.day} {_MONTHS[local.month - 1]} {local.year}, {local:%H:%M}"


def _when(listing: Listing) -> str:
    return format_time(listing.start_time)


def _for_request(db: Session, request: JoinRequest, type: NotificationType, title: str, body: str):
    return notify(
        db,
        request.applicant_id,
        type,
        title,
        body,
        listing_id=request.listing_id,
        join_request_id=request.id,
    )


# FR-27 olayları. Metinler kullanıcıya gösterilir; istemci `type` ile ayrım yapar.


def request_received(db: Session, listing: Listing, request: JoinRequest) -> None:
    approved = request.status is JoinRequestStatus.APPROVED
    notify(
        db,
        listing.organizer_id,
        T.JOIN_REQUEST_RECEIVED,
        "New participant" if approved else "New join request",
        f'joined "{listing.title}".' if approved else f'wants to join "{listing.title}".',
        listing_id=listing.id,
        join_request_id=request.id,
        actor_id=request.applicant.id,
    )


def membership_requested(
    db: Session, club_id: uuid.UUID, club_name: str, admin_ids: list[uuid.UUID], user_id: uuid.UUID
) -> None:
    """FR-27.1, US-34-S2: kulüp yöneticilerine."""
    for admin_id in admin_ids:
        notify(
            db,
            admin_id,
            T.MEMBERSHIP_REQUEST_RECEIVED,
            "New membership request",
            f'wants to join the club "{club_name}".',
            club_id=club_id,
            actor_id=user_id,
        )


def request_approved(db: Session, listing: Listing, request: JoinRequest) -> None:
    _for_request(
        db,
        request,
        T.JOIN_REQUEST_APPROVED,
        "Request approved",
        f'Your request to join "{listing.title}" was approved ({_when(listing)}).',
    )


def request_rejected(db: Session, listing: Listing, request: JoinRequest) -> None:
    _for_request(
        db,
        request,
        T.JOIN_REQUEST_REJECTED,
        "Request declined",
        f'Your request to join "{listing.title}" was declined.',
    )


def request_waitlisted(db: Session, listing: Listing, request: JoinRequest) -> None:
    _for_request(
        db,
        request,
        T.JOIN_REQUEST_WAITLISTED,
        "You are on the waitlist",
        f'"{listing.title}" is full. If a place opens up, it will be offered to you.',
    )


def request_expired(db: Session, listing: Listing, request: JoinRequest) -> None:
    _for_request(
        db,
        request,
        T.JOIN_REQUEST_EXPIRED,
        "Request expired",
        f'"{listing.title}" has started, so your request expired without an answer.',
    )


def offer_made(db: Session, listing: Listing, request: JoinRequest) -> None:
    deadline = f"{request.offer_expires_at.astimezone(ISTANBUL):%H:%M}"
    _for_request(
        db,
        request,
        T.WAITLIST_OFFER,
        "A place opened up for you",
        f'A place opened up in "{listing.title}". Confirm it by {deadline}.',
    )


def offer_expired(db: Session, listing: Listing, request: JoinRequest) -> None:
    _for_request(
        db,
        request,
        T.WAITLIST_OFFER_EXPIRED,
        "Offer expired",
        f'The place held for you in "{listing.title}" has expired.',
    )


def participant_removed(db: Session, listing: Listing, request: JoinRequest) -> None:
    _for_request(
        db,
        request,
        T.PARTICIPANT_REMOVED,
        "Removed from the activity",
        f'The organizer removed you from "{listing.title}".',
    )


def participant_removed_for_moderation(db: Session, listing: Listing, request: JoinRequest) -> None:
    _for_request(
        db,
        request,
        T.PARTICIPANT_REMOVED,
        "Removed from the activity",
        f'You were removed from "{listing.title}" after repeated flagged messages.',
    )


def participant_left(db: Session, listing: Listing, request: JoinRequest) -> None:
    notify(
        db,
        listing.organizer_id,
        T.PARTICIPANT_LEFT,
        "A participant left",
        f'left "{listing.title}".',
        listing_id=listing.id,
        join_request_id=request.id,
        actor_id=request.applicant.id,
    )


def listing_changed(db: Session, listing: Listing) -> None:
    """FR-11: tarih, saat veya yer değişince onaylı katılımcılara."""
    for request in _approved(listing):
        _for_request(
            db,
            request,
            T.LISTING_CHANGED,
            "Activity changed",
            f'The time or place of "{listing.title}" changed: {_when(listing)}.',
        )


def listing_cancelled(db: Session, listing: Listing, too_few: int | None = None) -> int:
    """FR-12: onaylı, bekleme listesindeki ve teklif almış kullanıcılara. Sayıyı döner.

    `too_few`: en az katılımcı sayısına ulaşılmadığı için sistemin iptali (#171); sayılan kişi
    sayısıdır. Bu durumda bekleyen istek sahipleri ve organizatör de bildirim alır."""
    statuses = {JoinRequestStatus.APPROVED, JoinRequestStatus.WAITLISTED, JoinRequestStatus.OFFERED}
    if too_few is not None:
        statuses.add(JoinRequestStatus.PENDING)
    affected = [r for r in listing.join_requests if r.status in statuses]
    if too_few is None:
        body = f'"{listing.title}" ({_when(listing)}) was cancelled.'
    else:
        body = (
            f'"{listing.title}" ({_when(listing)}) was cancelled because not enough people joined.'
        )
    for request in affected:
        _for_request(db, request, T.LISTING_CANCELLED, "Activity cancelled", body)
    if too_few is not None:
        notify(
            db,
            listing.organizer_id,
            T.LISTING_CANCELLED,
            "Activity cancelled",
            f'Your activity "{listing.title}" ({_when(listing)}) was cancelled automatically: '
            f"{too_few} of the {listing.min_participants} people needed had joined 3 hours "
            "before the start.",
            listing_id=listing.id,
        )
    return len(affected)


def participants_needed(db: Session, listing: Listing, count: int) -> None:
    """#171: başlangıca 24 saat kala en az katılımcı sayısına ulaşılmadıysa organizatöre (bir
    kez)."""
    key = f"participants-needed:{listing.id}"
    if db.scalar(select(Notification.id).where(Notification.dedup_key == key)):
        return
    missing = listing.min_participants - count
    notify(
        db,
        listing.organizer_id,
        T.PARTICIPANTS_NEEDED,
        "More participants needed",
        f'"{listing.title}" ({_when(listing)}) needs {missing} more '
        f"participant{'' if missing == 1 else 's'}. If fewer than {listing.min_participants} "
        "people have joined 3 hours before the start, it is cancelled automatically.",
        listing_id=listing.id,
        dedup_key=key,
    )


def content_under_review(db: Session, listing: Listing) -> None:
    """FR-45: işaretlenen ilanın organizatörüne."""
    notify(
        db,
        listing.organizer_id,
        T.CONTENT_UNDER_REVIEW,
        "Your listing is under review",
        f'"{listing.title}" is hidden from other users until a moderator reviews it.',
        listing_id=listing.id,
    )


def _approved(listing: Listing) -> list[JoinRequest]:
    return [r for r in listing.join_requests if r.status is JoinRequestStatus.APPROVED]


# ───────── hatırlatmalar (FR-29) ─────────


def _remaining(listing: Listing, now: datetime) -> str:
    minutes = max(1, round((listing.start_time - now) / timedelta(minutes=1)))
    if minutes < 60:
        return f"{minutes} minute" + ("" if minutes == 1 else "s")
    hours = (minutes + 30) // 60
    return f"{hours} hour" + ("" if hours == 1 else "s")


def send_reminders(db: Session, now: datetime) -> int:
    """Başlangıcına 24 veya 2 saatten az kalan ilanların onaylı katılımcılarına birer hatırlatma.

    Her (ilan, katılımcı, süre) için bir kez gönderilir (`dedup_key`). Son 2 saatte onaylanan
    katılımcıya 24 saat hatırlatması gitmez; metinde gerçekten kalan süre yazar. Gönderilen
    sayıyı döner.
    """
    sent = 0
    window_start = now
    for before, label in REMINDERS:
        listings = db.scalars(
            select(Listing).where(
                Listing.status.in_([ListingStatus.OPEN, ListingStatus.FULL]),
                Listing.moderation_status != ModerationStatus.REMOVED,
                Listing.start_time > window_start,
                Listing.start_time <= now + before,
            )
        ).all()
        window_start = now + before
        for listing in listings:
            for request in _approved(listing):
                key = f"reminder:{label}:{listing.id}:{request.applicant_id}"
                if db.scalar(select(Notification.id).where(Notification.dedup_key == key)):
                    continue
                notify(
                    db,
                    request.applicant_id,
                    T.ACTIVITY_REMINDER,
                    "Activity coming up",
                    f'"{listing.title}" starts in about {_remaining(listing, now)} '
                    f"({_when(listing)}).",
                    listing_id=listing.id,
                    join_request_id=request.id,
                    dedup_key=key,
                )
                sent += 1
    try:
        db.commit()
    except IntegrityError:  # Başka bir örnek aynı hatırlatmayı aynı anda yazdı.
        db.rollback()
    return sent


# ───────── push gönderimi (FR-28) ─────────


def deliver_pending_pushes(db: Session, sender: PushSender, now: datetime, limit: int = 100) -> int:
    """Bekleyen bildirimleri push olarak gönderir; gönderilen sayıyı döner."""
    if isinstance(sender, ExpoPushSender):
        return deliver_expo_pushes(db, sender, now, limit)

    pending = db.scalars(
        select(Notification)
        .where(
            Notification.push_status == PushStatus.PENDING.value,
            Notification.push_next_attempt_at <= now,
            ~select(PushDelivery.notification_id)
            .where(PushDelivery.notification_id == Notification.id)
            .exists(),
        )
        .order_by(Notification.created_at)
        .limit(limit)
        .with_for_update(skip_locked=True)
    ).all()
    delivered = 0
    for notification in pending:
        disabled = db.get(DisabledPushType, (notification.user_id, notification.type))
        tokens = list(
            db.scalars(select(PushToken.token).where(PushToken.user_id == notification.user_id))
        )
        if disabled is not None or not tokens:
            notification.push_status = PushStatus.SKIPPED.value
            continue
        message = PushMessage(
            tokens=tokens,
            title=notification.title,
            body=notification.text,
            data={
                key: str(value)
                for key, value in (
                    ("notificationId", notification.id),
                    ("type", notification.type),
                    ("listingId", notification.listing_id),
                    ("joinRequestId", notification.join_request_id),
                )
                if value is not None
            },
        )
        try:
            sender.send(message)
        except Exception:
            _retry_push(notification, now)
            continue
        notification.push_status = PushStatus.SENT.value
        delivered += 1
    db.commit()
    return delivered


def _retry_push(notification: Notification, now: datetime) -> None:
    notification.push_attempts += 1
    if notification.push_attempts >= MAX_PUSH_ATTEMPTS:
        notification.push_status = PushStatus.FAILED.value
    else:
        delay = PUSH_RETRY_BASE * 2 ** (notification.push_attempts - 1)
        notification.push_next_attempt_at = now + delay


# ───────── kullanıcı uç noktaları ─────────


def unread_counts(db: Session, user_id: uuid.UUID) -> tuple[int, dict[NotificationGroup, int]]:
    """(tüm okunmamışlar, grup başına okunmamışlar); tür başına tek bir GROUP BY sorgusu (#165)."""
    by_group = dict.fromkeys(NotificationGroup, 0)
    total = 0
    rows = db.execute(
        select(Notification.type, func.count())
        .where(Notification.user_id == user_id, Notification.read_at.is_(None))
        .group_by(Notification.type)
    )
    for type_, count in rows:
        total += count
        if type_ in GROUP_OF:
            by_group[GROUP_OF[type_]] += count
    return total, by_group


def list_for_user(
    db: Session,
    user_id: uuid.UUID,
    unread_only: bool,
    page: int,
    page_size: int,
    group: NotificationGroup | None = None,
) -> tuple[list[Notification], int]:
    """(sayfadaki bildirimler, toplam); en yeni önce. `group` verilirse yalnızca o grubun
    türleri (#165); filtre sorguda uygulanır, böylece sayfa ve toplam doğru kalır."""
    base = select(Notification).where(Notification.user_id == user_id)
    if unread_only:
        base = base.where(Notification.read_at.is_(None))
    if group is not None:
        base = base.where(Notification.type.in_([t.value for t in NOTIFICATION_GROUPS[group]]))
    total = db.scalar(select(func.count()).select_from(base.subquery()))
    items = db.scalars(
        base.order_by(Notification.created_at.desc(), Notification.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return list(items), total


def mark_read(db: Session, user_id: uuid.UUID, notification_id: uuid.UUID) -> None:
    notification = db.get(Notification, notification_id)
    if notification is None or notification.user_id != user_id:
        raise ApiError(404, "NOT_FOUND", "Not found", "This notification does not exist.")
    if notification.read_at is None:
        notification.read_at = clock.now()
        db.commit()


def mark_all_read(db: Session, user_id: uuid.UUID) -> None:
    db.execute(
        update(Notification)
        .where(Notification.user_id == user_id, Notification.read_at.is_(None))
        .values(read_at=clock.now())
    )
    db.commit()


def delete_all_for_user(db: Session, user_id: uuid.UUID) -> None:
    """Hesap silmede (FR-06.1): bildirimler, push tercihleri ve cihaz token'ları silinir;
    silinmiş hesabın cihazına push gitmez. Commit çağırana aittir."""
    db.execute(delete(Notification).where(Notification.user_id == user_id))
    db.execute(delete(DisabledPushType).where(DisabledPushType.user_id == user_id))
    db.execute(delete(PushToken).where(PushToken.user_id == user_id))


def disabled_types(db: Session, user_id: uuid.UUID) -> set[str]:
    return set(db.scalars(select(DisabledPushType.type).where(DisabledPushType.user_id == user_id)))


def set_preferences(db: Session, user_id: uuid.UUID, prefs: dict[NotificationType, bool]) -> None:
    """Listede olmayan türler açık kalır (API sözleşmesi)."""
    db.execute(delete(DisabledPushType).where(DisabledPushType.user_id == user_id))
    for type, enabled in prefs.items():
        if not enabled:
            db.add(DisabledPushType(user_id=user_id, type=type.value))
    db.commit()


def register_token(db: Session, user_id: uuid.UUID, token: str, platform: str) -> None:
    """Aynı token için tekrar çağrılabilir; token başka hesaptaysa bu hesaba geçer."""
    record = db.get(PushToken, token)
    if record is None:
        db.add(PushToken(token=token, user_id=user_id, platform=platform, updated_at=clock.now()))
    else:
        record.user_id = user_id
        record.platform = platform
        record.updated_at = clock.now()
    db.commit()


def remove_token(db: Session, user_id: uuid.UUID, token: str) -> None:
    db.execute(delete(PushToken).where(PushToken.token == token, PushToken.user_id == user_id))
    db.commit()


# ───────── mesaj panosu (#45) ─────────


def new_message(
    db: Session, listing: Listing, recipient_ids: list[uuid.UUID], author_id: uuid.UUID
) -> None:
    """Panodaki diğer üyelere. Okunmamış bir `new_message` bildirimi varsa yenisi eklenmez:
    hareketli bir panoda kullanıcı her mesaj için ayrı bildirim almaz."""
    for user_id in recipient_ids:
        unread = db.scalar(
            select(Notification.id).where(
                Notification.user_id == user_id,
                Notification.listing_id == listing.id,
                Notification.type == T.NEW_MESSAGE.value,
                Notification.read_at.is_(None),
            )
        )
        if unread is None:
            notify(
                db,
                user_id,
                T.NEW_MESSAGE,
                "New message",
                f'wrote on the board of "{listing.title}".',
                listing_id=listing.id,
                actor_id=author_id,
            )


def message_under_review(db: Session, listing: Listing, author_id: uuid.UUID) -> None:
    """FR-45: işaretlenen mesajın yazarına."""
    notify(
        db,
        author_id,
        T.CONTENT_UNDER_REVIEW,
        "Your message is under review",
        f'Your message on the board of "{listing.title}" is hidden from other members '
        "until a moderator reviews it.",
        listing_id=listing.id,
    )


def bio_under_review(db: Session, user_id: uuid.UUID) -> None:
    """FR-45: işaretlenen bio'nun yazarına."""
    notify(
        db,
        user_id,
        T.CONTENT_UNDER_REVIEW,
        "Your bio is under review",
        "The bio on your profile is hidden from other users until a moderator reviews it.",
    )
