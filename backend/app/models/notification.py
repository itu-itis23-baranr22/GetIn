"""Uygulama içi bildirimler, push token'ları ve push tercihleri (WBS-9.2, #42; FR-27 – FR-29).

Push gönderimi "outbox" düzeniyle yapılır: her bildirim `push_status = pending` ile yazılır,
arka plan görevi (services/jobs.py) bekleyenleri gönderir ve hata olursa yeniden dener.
"""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core import clock
from app.models.base import Base
from app.models.types import UtcDateTime

if TYPE_CHECKING:
    from app.models.user import User


class NotificationType(StrEnum):
    """FR-27 olay türleri (API sözleşmesi: NotificationType) + `participant_left` (US-21-S1)."""

    JOIN_REQUEST_RECEIVED = "join_request_received"
    MEMBERSHIP_REQUEST_RECEIVED = "membership_request_received"
    JOIN_REQUEST_APPROVED = "join_request_approved"
    JOIN_REQUEST_REJECTED = "join_request_rejected"
    JOIN_REQUEST_EXPIRED = "join_request_expired"
    JOIN_REQUEST_WAITLISTED = "join_request_waitlisted"
    WAITLIST_OFFER = "waitlist_offer"
    WAITLIST_OFFER_EXPIRED = "waitlist_offer_expired"
    PARTICIPANT_REMOVED = "participant_removed"
    PARTICIPANT_LEFT = "participant_left"
    LISTING_CHANGED = "listing_changed"
    LISTING_CANCELLED = "listing_cancelled"
    # #171: başlangıca 24 saat kala en az katılımcı sayısına ulaşılmadıysa organizatöre.
    PARTICIPANTS_NEEDED = "participants_needed"
    LISTING_REMOVED = "listing_removed"
    NEW_MESSAGE = "new_message"
    ACTIVITY_REMINDER = "activity_reminder"
    RATING_WINDOW_OPENED = "rating_window_opened"
    MARKED_NO_SHOW = "marked_no_show"
    DISPUTE_DECIDED = "dispute_decided"
    CLUB_REQUEST_DECIDED = "club_request_decided"
    CONTENT_UNDER_REVIEW = "content_under_review"
    CONTENT_RESTORED = "content_restored"
    CONTENT_REMOVED = "content_removed"
    ACCOUNT_SUSPENDED = "account_suspended"
    ACCOUNT_BANNED = "account_banned"
    ACCOUNT_REINSTATED = "account_reinstated"


class NotificationGroup(StrEnum):
    """Bildirim listesindeki sekmeler (#165). Türler `NOTIFICATION_GROUPS`'ta gruplanır."""

    REQUESTS = "requests"
    ACTIVITIES = "activities"
    MESSAGES = "messages"
    RATINGS = "ratings"
    ACCOUNT = "account"


_T = NotificationType
# Her tür tam bir gruptadır (tests/backend/notifications/test_165_groups.py denetler); yeni bir
# tür eklenince buraya da eklenmeli.
NOTIFICATION_GROUPS: dict[NotificationGroup, tuple[NotificationType, ...]] = {
    NotificationGroup.REQUESTS: (
        _T.JOIN_REQUEST_RECEIVED,
        _T.JOIN_REQUEST_APPROVED,
        _T.JOIN_REQUEST_REJECTED,
        _T.JOIN_REQUEST_EXPIRED,
        _T.JOIN_REQUEST_WAITLISTED,
        _T.WAITLIST_OFFER,
        _T.WAITLIST_OFFER_EXPIRED,
        _T.MEMBERSHIP_REQUEST_RECEIVED,
    ),
    NotificationGroup.ACTIVITIES: (
        _T.LISTING_CHANGED,
        _T.LISTING_CANCELLED,
        _T.LISTING_REMOVED,
        _T.PARTICIPANT_LEFT,
        _T.PARTICIPANT_REMOVED,
        _T.ACTIVITY_REMINDER,
        _T.PARTICIPANTS_NEEDED,
    ),
    NotificationGroup.MESSAGES: (_T.NEW_MESSAGE,),
    NotificationGroup.RATINGS: (
        _T.RATING_WINDOW_OPENED,
        _T.MARKED_NO_SHOW,
        _T.DISPUTE_DECIDED,
    ),
    NotificationGroup.ACCOUNT: (
        _T.CLUB_REQUEST_DECIDED,
        _T.CONTENT_UNDER_REVIEW,
        _T.CONTENT_RESTORED,
        _T.CONTENT_REMOVED,
        _T.ACCOUNT_SUSPENDED,
        _T.ACCOUNT_BANNED,
        _T.ACCOUNT_REINSTATED,
    ),
}
GROUP_OF: dict[str, NotificationGroup] = {
    type_.value: group for group, members in NOTIFICATION_GROUPS.items() for type_ in members
}


class PushStatus(StrEnum):
    PENDING = "pending"  # gönderilecek (veya yeniden denenecek)
    SENT = "sent"
    SKIPPED = "skipped"  # kullanıcı bu türü kapatmış veya kayıtlı cihazı yok
    FAILED = "failed"  # deneme hakkı bitti


def _values(enum_cls: type[StrEnum]) -> str:
    return ", ".join(f"'{member.value}'" for member in enum_cls)


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint(f"type IN ({_values(NotificationType)})", name="ck_notifications_type"),
        CheckConstraint(
            f"push_status IN ({_values(PushStatus)})", name="ck_notifications_push_status"
        ),
        # Aynı hatırlatma iki kez gönderilmesin (FR-29).
        UniqueConstraint("dedup_key", name="uq_notifications_dedup_key"),
        Index("ix_notifications_user_id_created_at", "user_id", "created_at"),
        Index("ix_notifications_actor_id", "actor_id"),
        Index("ix_notifications_push_status_next_attempt", "push_status", "push_next_attempt_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE", name="fk_notifications_user_id")
    )
    type: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(120))
    # `actor_id` doluysa metin kişinin adı olmadan saklanır; kullanıcıya `text` gösterilir.
    body: Mapped[str] = mapped_column(String(500))
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL", name="fk_notifications_actor_id")
    )
    # Bildirime dokununca açılacak yer (API: target). İlan silinirse bağlantı kalkar.
    listing_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("listings.id", ondelete="SET NULL", name="fk_notifications_listing_id")
    )
    join_request_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey(
            "join_requests.id", ondelete="SET NULL", name="fk_notifications_join_request_id"
        ),
    )
    club_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    dedup_key: Mapped[str | None] = mapped_column(String(200))
    read_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    push_status: Mapped[str] = mapped_column(String(10), default=PushStatus.PENDING.value)
    push_attempts: Mapped[int] = mapped_column(Integer, default=0)
    push_next_attempt_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    created_at: Mapped[datetime] = mapped_column(
        UtcDateTime, default=lambda: clock.now(), server_default=func.now()
    )

    actor: Mapped["User | None"] = relationship(foreign_keys=[actor_id], lazy="selectin")

    @property
    def text(self) -> str:
        """Gösterilen metin. Ad saklanmaz, okunurken eklenir: hesap silinince "Deleted user"
        olur (FR-06.1)."""
        return f"{self.actor.display_name} {self.body}" if self.actor else self.body


class PushToken(Base):
    """Bir cihazın Expo push token'ı (FR-28). Aynı token başka hesapta açılırsa ona geçer."""

    __tablename__ = "push_tokens"
    __table_args__ = (
        CheckConstraint("platform IN ('android', 'ios')", name="ck_push_tokens_platform"),
        Index("ix_push_tokens_user_id", "user_id"),
    )

    token: Mapped[str] = mapped_column(String(200), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE", name="fk_push_tokens_user_id")
    )
    platform: Mapped[str] = mapped_column(String(10))
    updated_at: Mapped[datetime] = mapped_column(
        UtcDateTime, default=lambda: clock.now(), server_default=func.now()
    )


class PushDelivery(Base):
    """Expo delivery state. Token keys are digests of the device registrations."""

    __tablename__ = "push_deliveries"
    __table_args__ = (
        CheckConstraint(f"status IN ({_values(PushStatus)})", name="ck_push_deliveries_status"),
    )

    notification_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "notifications.id", ondelete="CASCADE", name="fk_push_deliveries_notification_id"
        ),
        primary_key=True,
    )
    token_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    token_updated_at: Mapped[datetime] = mapped_column(UtcDateTime)
    status: Mapped[str] = mapped_column(String(10))
    attempts: Mapped[int] = mapped_column(Integer)
    next_attempt_at: Mapped[datetime] = mapped_column(UtcDateTime)
    ticket_id: Mapped[str | None] = mapped_column(String(200))
    receipt_deadline_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class DisabledPushType(Base):
    """Kullanıcının push'u kapattığı türler (FR-28, US-38). Listede olmayan türler açıktır."""

    __tablename__ = "disabled_push_types"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE", name="fk_disabled_push_types_user_id"),
        primary_key=True,
    )
    type: Mapped[str] = mapped_column(String(40), primary_key=True)
