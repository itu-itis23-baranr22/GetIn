"""Daily count of descriptions sent to the AI service (#48, NFR-15.2)."""

import uuid
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models.listing_parse import ListingParseRequest


def count_since(db: Session, user_id: uuid.UUID, since: datetime) -> int:
    return db.scalar(
        select(func.count())
        .select_from(ListingParseRequest)
        .where(ListingParseRequest.user_id == user_id, ListingParseRequest.created_at >= since)
    )


def add(db: Session, user_id: uuid.UUID, now: datetime) -> None:
    db.add(ListingParseRequest(id=uuid.uuid4(), user_id=user_id, created_at=now))


def delete_before(db: Session, before: datetime) -> None:
    """Rows of every user older than `before`; they no longer count for any limit."""
    db.execute(delete(ListingParseRequest).where(ListingParseRequest.created_at < before))


def delete_for_user(db: Session, user_id: uuid.UUID) -> None:
    db.execute(delete(ListingParseRequest).where(ListingParseRequest.user_id == user_id))
