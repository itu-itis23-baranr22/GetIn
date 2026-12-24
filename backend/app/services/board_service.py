"""İlan mesaj panosu (WBS-10.1, #45; FR-30 – FR-32, FR-44, FR-45).

Panoyu yalnızca organizatör ve onaylı katılımcılar okur ve yazar (FR-30). İstemciler
`after` ile son aldıkları mesajdan sonrasını yoklar (FR-31). Mesajlar her zaman eklendikleri
sırayla döner: mesaj yazılırken ilan satırı kilitlenir ve her mesaj o ilandaki son mesajdan
kesin sonra bir zaman alır; böylece yoklama hiçbir mesajı atlamaz.
"""

import uuid
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import get_settings
from app.core.errors import ApiError, field_error, unauthenticated
from app.models.listing import Listing
from app.models.message import BoardMessage
from app.models.user import User
from app.moderation import (
    ContentRef,
    ContentType,
    ModerationCategory,
    ModerationService,
    Visibility,
)
from app.services import listing_service, participation_service
from app.services import notification_service as notices

MAX_PAGE = 100
# Kullanıcının tüm panolar genelinde üst üste bu kadar işaretli mesajı varsa bir sonraki
# işaretlenen mesaj moderasyon kuyruğuna düşmeden reddedilir ve katılımcı etkinlikten çıkarılır.
MAX_CONSECUTIVE_FLAGGED_MESSAGES = 3
_FLAGGED_STATUSES = frozenset({"under_review", "removed"})


def _check_member(listing: Listing | None, user: User) -> Listing:
    if listing is None or not listing_service.can_view(listing, user):
        raise ApiError(
            404, "NOT_FOUND", "Not found", "This listing does not exist or is no longer available."
        )
    if not listing_service.can_see_exact_location(listing, user):  # organizatör veya onaylı
        raise ApiError(
            403,
            "BOARD_ACCESS_DENIED",
            "Board not available",
            "Only the organizer and approved participants can use this message board.",
        )
    return listing


def members(listing: Listing) -> list[uuid.UUID]:
    approved = [
        r.applicant_id
        for r in listing.join_requests
        if r.status is participation_service.S.APPROVED
    ]
    return [listing.organizer_id, *approved]


def body_for(message: BoardMessage, viewer: User) -> str | None:
    """İncelemedeki mesajı yalnızca yazarı görür; moderatörün kaldırdığını kimse görmez."""
    if message.moderation_status == "visible":
        return message.body
    if message.moderation_status == "under_review" and message.author_id == viewer.id:
        return message.body
    return None


def list_messages(
    db: Session, listing_id: uuid.UUID, user: User, after: uuid.UUID | None, limit: int
) -> tuple[list[BoardMessage], uuid.UUID | None]:
    """Yeni mesajlar: (mesajlar, sonraki imleç). İmleç yalnızca daha fazla mesaj varsa döner."""
    _check_member(db.get(Listing, listing_id), user)
    query = (
        select(BoardMessage)
        .where(BoardMessage.listing_id == listing_id, BoardMessage.deleted_at.is_(None))
        .order_by(BoardMessage.created_at)
    )
    if after is not None:
        cursor = db.get(BoardMessage, after)
        if cursor is None or cursor.listing_id != listing_id:
            raise field_error("after", "unknown_message", "This message is not on this board.")
        query = query.where(BoardMessage.created_at > cursor.created_at)
    items = list(db.scalars(query.limit(limit + 1)))
    more = len(items) > limit
    items = items[:limit]
    return items, (items[-1].id if more else None)


def changed_messages(
    db: Session, listing_id: uuid.UUID, user: User, since: datetime, limit: int
) -> list[BoardMessage]:
    """`since`'ten sonra silinen veya moderasyon durumu değişen mesajlar (silinenler dahil).

    İstemci yeni mesajları `after` ile, değişiklikleri bununla yoklar; böylece silinen mesajı
    göstermeye veya geri getirileni boş göstermeye devam etmez.
    """
    _check_member(db.get(Listing, listing_id), user)
    return list(
        db.scalars(
            select(BoardMessage)
            .where(
                BoardMessage.listing_id == listing_id,
                BoardMessage.updated_at >= since,  # aynı andaki değişiklik kaçmasın
                BoardMessage.updated_at > BoardMessage.created_at,
            )
            .order_by(BoardMessage.updated_at)
            .limit(limit)
        )
    )


def _next_time(db: Session, listing_id: uuid.UUID, now: datetime) -> datetime:
    latest = db.scalar(
        select(BoardMessage.created_at)
        .where(BoardMessage.listing_id == listing_id)
        .order_by(BoardMessage.created_at.desc())
        .limit(1)
    )
    if latest is not None and latest >= now:
        return latest + timedelta(microseconds=1)
    return now


def mark_under_review(
    db: Session, listing: Listing, message: BoardMessage, now: datetime | None = None
) -> None:
    """FR-45: işaretlenen mesajı yalnızca yazarına görünür yapar ve yazara bildirim gönderir."""
    if message.moderation_status == "visible":
        message.moderation_status = "under_review"
        if now is not None:
            # changedSince yoklaması updated_at > created_at koşuluna bakar (FR-31).
            message.updated_at = (
                now if now > message.created_at else message.created_at + timedelta(microseconds=1)
            )
        if message.author_id is not None:
            notices.message_under_review(db, listing, message.author_id)


def _has_consecutive_flagged_streak(db: Session, user_id: uuid.UUID) -> bool:
    """Kullanıcının tüm etkinlik panolarındaki son N mesajının tamamı işaretli/kaldırılmış mı?

    Silinmiş mesajlar da sayılır: kullanıcı işaretlenen mesajını silerek sayacı sıfırlayamaz.
    Temiz (`visible`) bir mesaj yazılması veya moderatörün bir mesajı geri getirmesi seriyi kırar.
    """
    recent = db.scalars(
        select(BoardMessage.moderation_status)
        .where(BoardMessage.author_id == user_id)
        .order_by(BoardMessage.created_at.desc(), BoardMessage.id.desc())
        .limit(MAX_CONSECUTIVE_FLAGGED_MESSAGES)
    ).all()
    return len(recent) == MAX_CONSECUTIVE_FLAGGED_MESSAGES and all(
        status in _FLAGGED_STATUSES for status in recent
    )


def post_message(
    db: Session, listing_id: uuid.UUID, user: User, body: str, moderation: ModerationService
) -> BoardMessage:
    """FR-30, US-23-S1. Mesaj denetlenir; işaretlenirse yalnızca yazar görür (FR-44, FR-45).

    Denetim (`classify`) ilan kilidinden önce yapılır: yapay zekâ çağrısı saniyeler sürebilir
    ve bu sürede aynı ilandaki katılım işlemleri beklememeli. Kullanıcının tüm panolar genelinde
    üst üste 3 işaretli mesajı zaten varsa 4. ve sonraki işaretli mesajlar moderasyon kuyruğuna
    eklenmeden reddedilir ve onaylı katılımcı etkinlikten çıkarılır (organizatör hariç).
    """
    _check_member(db.get(Listing, listing_id), user)
    message_id = uuid.uuid4()
    ref = ContentRef(ContentType.MESSAGE, str(message_id), body)
    decision = moderation.classify(ref)
    flagged = decision.category is not ModerationCategory.SAFE

    if flagged:
        # Kilit sırası: users → listings (hesap silme / profil düzenleme ile deadlock olmaz).
        db.refresh(user, with_for_update={"of": User, "key_share": True})
        if user.is_deleted:
            raise unauthenticated()

    listing = _check_member(participation_service.lock_listing(db, listing_id), user)

    if flagged and _has_consecutive_flagged_streak(db, user.id):
        removed = participation_service.remove_for_moderation(db, listing, user, clock.now())
        if removed is not None:
            db.commit()
            raise ApiError(
                403,
                "REMOVED_FOR_FLAGGED_MESSAGES",
                "Removed from activity",
                "Your message was rejected and you were removed from this activity "
                "after repeated flagged messages.",
            )
        raise ApiError(
            403,
            "MESSAGE_REJECTED",
            "Message rejected",
            "Your message was rejected after repeated flagged messages.",
        )

    result = moderation.record(ref, decision)
    created_at = _next_time(db, listing.id, clock.now())
    message = BoardMessage(
        id=message_id,
        listing_id=listing.id,
        author_id=user.id,
        body=body,
        moderation_status="visible",
        created_at=created_at,
        updated_at=created_at,
    )
    db.add(message)
    if result.visibility is not Visibility.PUBLIC:
        mark_under_review(db, listing, message)
    else:
        others = [m for m in members(listing) if m != user.id]
        notices.new_message(db, listing, others, user.id)
    db.commit()
    db.refresh(message)
    return message


def delete_deadline(message: BoardMessage, listing: Listing, user: User) -> datetime | None:
    """Kullanıcının bu mesajı silebileceği son an (hariç); süresiz silebiliyorsa None.

    Silme hakkının kendisine (yazar veya organizatör) `may_delete` bakar. Süre mesajın
    gönderildiği andan (`created_at`) başlar (#164).
    """
    settings = get_settings()
    if listing.organizer_id == user.id and settings.board_organizer_deletes_anytime:
        return None
    return message.created_at + timedelta(hours=settings.board_delete_window_hours)


def may_delete(message: BoardMessage, listing: Listing, user: User) -> bool:
    """FR-32: yazar kendi mesajını, organizatör panodaki her mesajı silebilir (süreden bağımsız)."""
    return message.deleted_at is None and user.id in (message.author_id, listing.organizer_id)


def deletion_rights(
    message: BoardMessage, listing: Listing, user: User, now: datetime
) -> tuple[bool, datetime | None]:
    """Yanıttaki (canDelete, deletableUntil): şu an silebilir mi ve ne zamana kadar."""
    if not may_delete(message, listing, user):
        return False, None
    until = delete_deadline(message, listing, user)
    if until is not None and now >= until:
        return False, None
    return True, until


def _window_text() -> str:
    hours = get_settings().board_delete_window_hours
    return f"{hours} hour" if hours == 1 else f"{hours} hours"


def delete_message(db: Session, listing_id: uuid.UUID, message_id: uuid.UUID, user: User) -> None:
    """FR-32, US-37: yazar kendi mesajını, organizatör panodaki her mesajı silebilir.

    #164: süre sınırı `delete_deadline`'da; süre geçtiyse 403 DELETE_WINDOW_PASSED.
    """
    listing = _check_member(db.get(Listing, listing_id), user)
    message = db.get(BoardMessage, message_id)
    if message is None or message.listing_id != listing_id or message.deleted_at is not None:
        raise ApiError(404, "NOT_FOUND", "Not found", "This message does not exist.")
    if not may_delete(message, listing, user):
        raise ApiError(403, "FORBIDDEN", "Not allowed", "You can only delete your own messages.")
    now = clock.now()
    until = delete_deadline(message, listing, user)
    if until is not None and now >= until:
        raise ApiError(
            403,
            "DELETE_WINDOW_PASSED",
            "Delete window passed",
            f"You can delete a message only within {_window_text()} after sending it.",
        )
    message.deleted_at = now
    message.updated_at = message.deleted_at
    db.commit()
