"""Per-device Expo delivery and receipt tracking for the push outbox."""

from datetime import datetime, timedelta
from hashlib import sha256

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.notification import (
    DisabledPushType,
    Notification,
    PushDelivery,
    PushStatus,
    PushToken,
)
from app.services.push import DEVICE_NOT_REGISTERED, ExpoPushSender, PushMessage

MAX_PUSH_ATTEMPTS = 5
PUSH_RETRY_BASE = timedelta(minutes=1)
FIRST_RECEIPT_CHECK = timedelta(minutes=15)
RECEIPT_RECHECK = timedelta(minutes=5)
RECEIPT_TIMEOUT = timedelta(hours=23)


def deliver_expo_pushes(db: Session, sender: ExpoPushSender, now: datetime, limit: int) -> int:
    due = (
        Notification.push_status == PushStatus.PENDING.value,
        Notification.push_next_attempt_at <= now,
    )
    ids = db.scalars(
        select(Notification.id)
        .where(*due)
        .order_by(Notification.push_next_attempt_at, Notification.id)
        .limit(limit)
    ).all()
    sent = 0
    for notification_id in ids:
        # Keep workers from sending the same notification concurrently. Commit per notification.
        notification = db.scalar(
            select(Notification)
            .where(Notification.id == notification_id, *due)
            .with_for_update(skip_locked=True)
        )
        if notification is not None:
            _process_notification(db, sender, notification, now)
            sent += notification.push_status == PushStatus.SENT.value
            db.commit()
    return sent


def _process_notification(
    db: Session, sender: ExpoPushSender, notification: Notification, now: datetime
) -> None:
    disabled = db.get(DisabledPushType, (notification.user_id, notification.type)) is not None
    targets = {
        sha256(token.encode()).hexdigest(): (token, updated_at)
        for token, updated_at in db.execute(
            select(PushToken.token, PushToken.updated_at).where(
                PushToken.user_id == notification.user_id
            )
        )
    }
    deliveries = db.scalars(
        select(PushDelivery)
        .where(PushDelivery.notification_id == notification.id)
        .order_by(PushDelivery.token_key)
    ).all()
    if not deliveries and not disabled:
        deliveries = [
            PushDelivery(
                notification_id=notification.id,
                token_key=key,
                token_updated_at=updated_at,
                next_attempt_at=now,
                status=PushStatus.PENDING.value,
                attempts=notification.push_attempts,
            )
            for key, (_, updated_at) in targets.items()
        ]
        db.add_all(deliveries)

    awaiting_receipt = {}
    ready_to_send = {}
    for delivery in deliveries:
        if delivery.status != PushStatus.PENDING.value or delivery.next_attempt_at > now:
            continue
        if delivery.ticket_id is not None:
            deadline = delivery.receipt_deadline_at
            if deadline is None or deadline <= now:
                delivery.status = PushStatus.FAILED.value
            else:
                awaiting_receipt[delivery.ticket_id] = (delivery, deadline)
        elif disabled or delivery.token_key not in targets:
            delivery.status = PushStatus.SKIPPED.value
        else:
            token, updated_at = targets[delivery.token_key]
            delivery.token_updated_at = updated_at
            ready_to_send[token] = delivery

    if awaiting_receipt:
        receipts = sender.get_receipts(list(awaiting_receipt))
        for ticket_id, (delivery, deadline) in awaiting_receipt.items():
            receipt = receipts.get(ticket_id)
            if receipt is None:
                delivery.next_attempt_at = min(now + RECEIPT_RECHECK, deadline)
            elif receipt.accepted:
                delivery.status = PushStatus.SENT.value
            else:
                _device_failure(
                    db,
                    notification,
                    delivery,
                    targets.get(delivery.token_key),
                    receipt.error,
                    receipt.retryable,
                    now,
                )

    if ready_to_send:
        tickets = sender.send(
            PushMessage(
                tokens=list(ready_to_send),
                title=notification.title,
                body=notification.text,
            )
        )
        for ticket in tickets:
            delivery = ready_to_send[ticket.token]
            if ticket.ticket_id is not None:
                delivery.ticket_id = ticket.ticket_id
                delivery.receipt_deadline_at = now + RECEIPT_TIMEOUT
                delivery.next_attempt_at = now + FIRST_RECEIPT_CHECK
            else:
                _device_failure(
                    db,
                    notification,
                    delivery,
                    targets.get(delivery.token_key),
                    ticket.error,
                    ticket.retryable,
                    now,
                )

    pending = [d.next_attempt_at for d in deliveries if d.status == PushStatus.PENDING.value]
    notification.push_attempts = max(
        (d.attempts for d in deliveries), default=notification.push_attempts
    )
    notification.push_next_attempt_at = min(pending) if pending else None
    if pending:
        return
    statuses = {delivery.status for delivery in deliveries}
    if PushStatus.SENT.value in statuses:
        notification.push_status = PushStatus.SENT.value
    elif PushStatus.FAILED.value in statuses:
        notification.push_status = PushStatus.FAILED.value
    else:
        notification.push_status = PushStatus.SKIPPED.value


def _device_failure(
    db: Session,
    notification: Notification,
    delivery: PushDelivery,
    target: tuple[str, datetime] | None,
    error: str | None,
    retryable: bool,
    now: datetime,
) -> None:
    if error == DEVICE_NOT_REGISTERED and target is not None:
        token, _ = target
        db.execute(
            delete(PushToken).where(
                PushToken.token == token,
                PushToken.user_id == notification.user_id,
                PushToken.updated_at == delivery.token_updated_at,
            )
        )
    if retryable:
        delivery.attempts += 1
        if delivery.attempts < MAX_PUSH_ATTEMPTS:
            delivery.ticket_id = None
            delivery.receipt_deadline_at = None
            delivery.next_attempt_at = now + PUSH_RETRY_BASE * 2 ** (delivery.attempts - 1)
            return
    delivery.status = PushStatus.FAILED.value
