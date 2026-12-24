"""İlan mesaj panosu uç noktaları (WBS-10.1, #45; FR-30 – FR-32, US-23, US-37)."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import AwareDatetime
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_moderation_service
from app.api.participation_views import user_summary
from app.core import clock
from app.core.database import get_db
from app.models.listing import Listing
from app.models.message import BoardMessage
from app.models.user import User
from app.moderation import ModerationService
from app.schemas.message import MessageCreate, MessageList, MessageOut
from app.services import board_service as service

router = APIRouter(prefix="/listings/{listing_id}/messages", tags=["message-board"])


def _out(message: BoardMessage, viewer: User, listing: Listing, now: datetime) -> MessageOut:
    can_delete, deletable_until = service.deletion_rights(message, listing, viewer, now)
    return MessageOut(
        id=message.id,
        # Yazar hesabını sildiyse (FR-06, US-06-S3) mesaj kalır, yazar gösterilmez.
        author=(
            user_summary(message.author)
            if message.author and not message.author.is_deleted
            else None
        ),
        body=None if message.deleted_at else service.body_for(message, viewer),
        moderation_status=message.moderation_status,
        deleted=message.deleted_at is not None,
        created_at=message.created_at,
        updated_at=message.updated_at,
        can_delete=can_delete,
        deletable_until=deletable_until,
    )


@router.get("", response_model=MessageList)
def list_messages(
    listing_id: uuid.UUID,
    after: uuid.UUID | None = Query(default=None),
    changed_since: AwareDatetime | None = Query(default=None, alias="changedSince"),
    limit: int = Query(default=50, ge=1, le=service.MAX_PAGE),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageList:
    """Yeni mesajlar eskiden yeniye; istemci en fazla 10 saniyede bir `after` = son mesaj ile
    yoklar (FR-31). `changedSince` verilirse, o andan sonra silinen veya moderasyonu değişen
    mesajlar döner (`deleted: true` dahil); bir sonraki yoklama için `syncedAt` kullanılır."""
    synced_at = clock.now()
    if changed_since is not None:
        items = service.changed_messages(db, listing_id, user, changed_since, limit)
        cursor = None
    else:
        items, cursor = service.list_messages(db, listing_id, user, after, limit)
    # Servis ilanı zaten yükledi; db.get kimlik haritasından döner (ek sorgu yok).
    listing = db.get(Listing, listing_id)
    return MessageList(
        items=[_out(m, user, listing, synced_at) for m in items],
        next_cursor=cursor,
        synced_at=synced_at,
    )


@router.post("", response_model=MessageOut, status_code=status.HTTP_201_CREATED)
def post_message(
    listing_id: uuid.UUID,
    data: MessageCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    moderation: ModerationService = Depends(get_moderation_service),
) -> MessageOut:
    message = service.post_message(db, listing_id, user, data.body, moderation)
    return _out(message, user, db.get(Listing, listing_id), clock.now())


@router.delete("/{message_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_message(
    listing_id: uuid.UUID,
    message_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    service.delete_message(db, listing_id, message_id, user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
