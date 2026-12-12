"""Katılım istekleri ve bekleme listesi (WBS-9.1, #34; FR-22 – FR-26).

Bir kullanıcının bir ilan için tek satırı vardır. Geri çekilen veya süresi dolan istek
yeniden gönderilirse aynı satır kullanılır ve sıranın sonuna geçer (`requested_at`).
Bekleme listesi sırası, isteğin alınma sırasıdır (FR-24).
"""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Enum,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core import clock
from app.models.base import Base
from app.models.types import UtcDateTime
from app.models.user import User

if TYPE_CHECKING:
    from app.models.listing import Listing


class JoinRequestStatus(StrEnum):
    """Requirements Spec 2.1 notları + `removed` (organizatör çıkardı, API sözleşmesi)."""

    PENDING = "pending"
    APPROVED = "approved"
    WAITLISTED = "waitlisted"
    OFFERED = "offered"
    REJECTED = "rejected"
    EXPIRED = "expired"
    WITHDRAWN = "withdrawn"
    REMOVED = "removed"


# Kullanıcının hâlâ ilgilendiği istekler: aynı ilana yeni istek gönderemez (US-18-S2).
ACTIVE_STATUSES = frozenset(
    {
        JoinRequestStatus.PENDING,
        JoinRequestStatus.APPROVED,
        JoinRequestStatus.WAITLISTED,
        JoinRequestStatus.OFFERED,
    }
)


class JoinRequest(Base):
    __tablename__ = "join_requests"
    __table_args__ = (
        # FR-22: kullanıcı başına ilan başına tek istek.
        UniqueConstraint("listing_id", "applicant_id", name="uq_join_requests_listing_applicant"),
        CheckConstraint(
            "status IN ('pending', 'approved', 'waitlisted', 'offered', 'rejected', 'expired', "
            "'withdrawn', 'removed')",
            name="ck_join_requests_status",
        ),
        CheckConstraint(
            "(status = 'offered') = (offer_expires_at IS NOT NULL)",
            name="ck_join_requests_offer",
        ),
        # Bekleme listesi sırası ve kapasite sayımı.
        Index(
            "ix_join_requests_listing_id_status_requested_at",
            "listing_id",
            "status",
            "requested_at",
        ),
        # FR-55: bekleyen istek ve günlük istek sınırı; "isteklerim".
        Index("ix_join_requests_applicant_id_requested_at", "applicant_id", "requested_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    listing_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("listings.id", ondelete="CASCADE", name="fk_join_requests_listing_id")
    )
    applicant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE", name="fk_join_requests_applicant_id")
    )
    message: Mapped[str | None] = mapped_column(String(300))
    status: Mapped[JoinRequestStatus] = mapped_column(
        Enum(
            JoinRequestStatus,
            native_enum=False,
            create_constraint=False,
            length=20,
            values_callable=lambda members: [member.value for member in members],
        )
    )
    # Bekleme listesi sırası: isteğin alındığı an (yeniden gönderilince güncellenir).
    requested_at: Mapped[datetime] = mapped_column(UtcDateTime)
    approved_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    promoted_from_waitlist: Mapped[bool] = mapped_column(Boolean, default=False)
    offered_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    offer_expires_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    # FR-26, FR-37: son dakika iptali; güven puanı (#49) bunları sayar.
    last_minute_cancellation: Mapped[bool] = mapped_column(Boolean, default=False)
    # İlk son dakika iptalinin zamanı: "Often cancels" rozeti son 90 güne bakar (FR-54, #49).
    last_minute_cancelled_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    decided_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    reason: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(
        UtcDateTime, default=lambda: clock.now(), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        UtcDateTime, default=lambda: clock.now(), server_default=func.now()
    )

    applicant: Mapped[User] = relationship(lazy="joined")
    listing: Mapped["Listing"] = relationship(back_populates="join_requests")
