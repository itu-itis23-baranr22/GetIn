"""İlan mesaj panosu (WBS-10.1, #45; FR-30 – FR-32, FR-06)."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.types import UtcDateTime

if TYPE_CHECKING:
    from app.models.user import User


class BoardMessage(Base):
    __tablename__ = "board_messages"
    __table_args__ = (
        CheckConstraint(
            "moderation_status IN ('visible', 'under_review', 'removed')",
            name="ck_board_messages_moderation_status",
        ),
        # Polling: bir ilanın mesajları zamana göre (FR-31).
        Index("ix_board_messages_listing_id_created_at", "listing_id", "created_at"),
        # Değişiklik yoklaması: silinen veya moderasyonu değişen mesajlar (FR-31).
        Index("ix_board_messages_listing_id_updated_at", "listing_id", "updated_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    listing_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("listings.id", ondelete="CASCADE", name="fk_board_messages_listing_id")
    )
    # FR-06: hesap silinince mesaj kalır, yazar "silinmiş kullanıcı" olur.
    author_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL", name="fk_board_messages_author_id")
    )
    body: Mapped[str] = mapped_column(Text)
    moderation_status: Mapped[str] = mapped_column(String(20), default="visible")
    # Sıra ve polling imleci: bir ilanda kesin artan (posting sırasında ilan satırı kilitli).
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    deleted_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    # Silme ve moderasyon kararlarında güncellenir; `changedSince` yoklaması buna bakar.
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime)

    author: Mapped["User | None"] = relationship(lazy="joined")
