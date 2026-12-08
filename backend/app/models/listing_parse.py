"""Descriptions sent to the AI service to fill the listing form (#48, NFR-15.2).

Only the time of each request is stored, for the daily limit; the description itself is not.
Rows of earlier days are deleted when a new request is counted, and account deletion deletes
the user's rows (FR-06.1).
"""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Index, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.types import UtcDateTime


class ListingParseRequest(Base):
    __tablename__ = "listing_parse_requests"
    __table_args__ = (
        Index("ix_listing_parse_requests_user_id_created_at", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE", name="fk_listing_parse_requests_user_id")
    )
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
