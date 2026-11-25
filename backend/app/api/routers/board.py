"""İlan mesaj panosu uç noktaları (WBS-10.1, #45; FR-30 – FR-32, US-23, US-37)."""

import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_moderation_service
from app.api.participation_views import user_summary
from app.core.database import get_db
from app.models.message import BoardMessage
from app.models.user import User
from app.moderation import ModerationService
from app.schemas.message import MessageCreate, MessageList, MessageOut
from app.services import board_service as service

router = APIRouter(prefix="/listings/{listing_id}/messages", tags=["message-board"])


def _out(message: BoardMessage, viewer: User) -> MessageOut:
    return MessageOut(
        id=message.id,
        author=user_summary(message.author) if message.author else None,
        body=service.body_for(message, viewer),
        moderation_status=message.moderation_status,
        created_at=message.created_at,
    )


@router.get("", response_model=MessageList)
def list_messages(
    listing_id: uuid.UUID,
    after: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=service.MAX_PAGE),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageList:
    """Eskiden yeniye. İstemci en fazla 10 saniyede bir `after` = son mesaj ile yoklar (FR-31)."""
    items, cursor = service.list_messages(db, listing_id, user, after, limit)
    return MessageList(items=[_out(m, user) for m in items], next_cursor=cursor)


@router.post("", response_model=MessageOut, status_code=status.HTTP_201_CREATED)
def post_message(
    listing_id: uuid.UUID,
    data: MessageCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    moderation: ModerationService = Depends(get_moderation_service),
) -> MessageOut:
    message = service.post_message(db, listing_id, user, data.body, moderation)
    return _out(message, user)


@router.delete("/{message_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_message(
    listing_id: uuid.UUID,
    message_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    service.delete_message(db, listing_id, message_id, user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
