"""Yoklama, puanlar, engelleme ve no-show itirazları (WBS-11.1, #49; FR-33 – FR-38, FR-57).

Güven puanı saklanmaz: her okumada bu tablolardan, `join_requests.last_minute_cancellation` ve
`listings.late_cancellation`'dan hesaplanır (services/trust_service.py). Böylece bir olay
yalnızca bir kez sayılır ve itiraz kabul edilince puan kendiliğinden düzelir (FR-36.2, FR-36.3).
"""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.types import UtcDateTime
from app.models.user import User


class AttendanceStatus(StrEnum):
    """Sözleşmede `unmarked` da vardır; o satır olmamasıdır."""

    ATTENDED = "attended"
    NO_SHOW = "no_show"


class Attendance(Base):
    """Organizatörün onaylı bir katılımcı için işaretlemesi (FR-33.2). Satırı olmayan katılımcı
    yoklama kesinleşince gelmiş sayılır (FR-33.3)."""

    __tablename__ = "attendance"
    __table_args__ = (
        CheckConstraint("status IN ('attended', 'no_show')", name="ck_attendance_status"),
        Index("ix_attendance_user_id", "user_id"),
    )

    listing_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("listings.id", ondelete="CASCADE", name="fk_attendance_listing_id"),
        primary_key=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE", name="fk_attendance_user_id"),
        primary_key=True,
    )
    status: Mapped[str] = mapped_column(String(10))
    marked_at: Mapped[datetime] = mapped_column(UtcDateTime)


class Rating(Base):
    """Bir katılımcının başka bir katılımcıya verdiği 1-5 yıldız (FR-34.2). Puanlanan kişiye
    hiçbir zaman gösterilmez (FR-35.1). Hesabı silinen kullanıcının verdiği puan isimsiz kalır
    (`rater_id` NULL, FR-06.6)."""

    __tablename__ = "ratings"
    __table_args__ = (
        CheckConstraint("stars BETWEEN 1 AND 5", name="ck_ratings_stars"),
        CheckConstraint("rater_id IS NULL OR rater_id <> ratee_id", name="ck_ratings_not_self"),
        UniqueConstraint("listing_id", "rater_id", "ratee_id", name="uq_ratings_listing_rater"),
        Index("ix_ratings_ratee_id", "ratee_id"),
        Index("ix_ratings_rater_id", "rater_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    listing_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("listings.id", ondelete="CASCADE", name="fk_ratings_listing_id")
    )
    rater_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL", name="fk_ratings_rater_id")
    )
    ratee_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE", name="fk_ratings_ratee_id")
    )
    stars: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)


class Block(Base):
    """Kullanıcı engelleme (FR-38): engellenen, engelleyenin ilanlarını görmez; ikisi de
    diğerinin etkinliğine yeni istek gönderemez. Önceki katılımlar kalır (FR-38.3)."""

    __tablename__ = "blocks"
    __table_args__ = (
        CheckConstraint("blocker_id <> blocked_id", name="ck_blocks_not_self"),
        Index("ix_blocks_blocked_id", "blocked_id"),
    )

    blocker_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE", name="fk_blocks_blocker_id"),
        primary_key=True,
    )
    blocked_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE", name="fk_blocks_blocked_id"),
        primary_key=True,
    )
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)

    blocked: Mapped[User] = relationship(foreign_keys=[blocked_id], lazy="joined")


class DisputeStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"


class NoShowDispute(Base):
    """No-show işaretlemesine itiraz (FR-57). İlan başına kullanıcının tek itirazı vardır;
    moderasyon kuyruğunda `no_show_dispute` kaydıyla görünür (FR-57.3)."""

    __tablename__ = "no_show_disputes"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'accepted', 'rejected')", name="ck_no_show_disputes_status"
        ),
        UniqueConstraint("listing_id", "user_id", name="uq_no_show_disputes_listing_user"),
        Index("ix_no_show_disputes_user_id", "user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    listing_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("listings.id", ondelete="CASCADE", name="fk_no_show_disputes_listing_id")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE", name="fk_no_show_disputes_user_id")
    )
    explanation: Mapped[str] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(10), default=DisputeStatus.PENDING.value)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    decided_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    decided_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL", name="fk_no_show_disputes_decided_by_id")
    )
    decision_reason: Mapped[str | None] = mapped_column(String(500))

    user: Mapped[User] = relationship(foreign_keys=[user_id], lazy="joined")
