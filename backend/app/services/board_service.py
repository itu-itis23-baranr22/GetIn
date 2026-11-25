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
from app.core.errors import ApiError, field_error
from app.models.listing import Listing
from app.models.message import BoardMessage
from app.models.user import User
from app.moderation import ContentRef, ContentType, ModerationService, Visibility
from app.services import listing_service, participation_service
from app.services import notification_service as notices

MAX_PAGE = 100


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
    """(mesajlar, sonraki imleç). İmleç yalnızca daha fazla mesaj varsa döner."""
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


def post_message(
    db: Session, listing_id: uuid.UUID, user: User, body: str, moderation: ModerationService
) -> BoardMessage:
    """FR-30, US-23-S1. Mesaj denetlenir; işaretlenirse yalnızca yazar görür (FR-44, FR-45)."""
    listing = _check_member(participation_service.lock_listing(db, listing_id), user)
    now = clock.now()
    message = BoardMessage(
        id=uuid.uuid4(),
        listing_id=listing.id,
        author_id=user.id,
        body=body,
        moderation_status="visible",
        created_at=_next_time(db, listing.id, now),
    )
    result = moderation.check(ContentRef(ContentType.MESSAGE, str(message.id), body))
    db.add(message)
    if result.visibility is not Visibility.PUBLIC:
        message.moderation_status = "under_review"
        notices.message_under_review(db, listing, user.id)
    else:
        others = [m for m in members(listing) if m != user.id]
        notices.new_message(db, listing, others, user.display_name)
    db.commit()
    db.refresh(message)
    return message


def delete_message(db: Session, listing_id: uuid.UUID, message_id: uuid.UUID, user: User) -> None:
    """FR-32, US-37: yazar kendi mesajını, organizatör panodaki her mesajı silebilir."""
    listing = _check_member(db.get(Listing, listing_id), user)
    message = db.get(BoardMessage, message_id)
    if message is None or message.listing_id != listing_id or message.deleted_at is not None:
        raise ApiError(404, "NOT_FOUND", "Not found", "This message does not exist.")
    if message.author_id != user.id and listing.organizer_id != user.id:
        raise ApiError(403, "FORBIDDEN", "Not allowed", "You can only delete your own messages.")
    message.deleted_at = clock.now()
    db.commit()
