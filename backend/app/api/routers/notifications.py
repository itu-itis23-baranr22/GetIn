"""Bildirim uç noktaları (WBS-9.2, #42; FR-27, FR-28, US-22, US-38)."""

import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.notification import GROUP_OF, Notification, NotificationGroup, NotificationType
from app.models.user import User
from app.schemas.notification import (
    NotificationOut,
    NotificationPage,
    NotificationPreferences,
    NotificationTarget,
    PushPreference,
    PushTokenRequest,
    UnreadByGroup,
)
from app.services import notification_service as service

router = APIRouter(tags=["notifications"])


def _out(notification: Notification) -> NotificationOut:
    return NotificationOut(
        id=notification.id,
        type=notification.type,
        group=GROUP_OF[notification.type],
        title=notification.title,
        body=notification.text,
        target=NotificationTarget(
            listing_id=notification.listing_id,
            club_id=notification.club_id,
            join_request_id=notification.join_request_id,
        ),
        read_at=notification.read_at,
        created_at=notification.created_at,
    )


@router.get("/notifications", response_model=NotificationPage)
def list_notifications(
    unread_only: bool = Query(default=False, alias="unreadOnly"),
    group: NotificationGroup | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationPage:
    """En yeni önce. `group` verilirse yalnızca o grubun türleri (#165). `unreadCount` ve
    `unreadByGroup` her zaman tüm okunmamışları sayar (filtreden bağımsız)."""
    items, total = service.list_for_user(db, user.id, unread_only, page, page_size, group)
    unread, unread_by_group = service.unread_counts(db, user.id)
    return NotificationPage(
        page=page,
        page_size=page_size,
        total_items=total,
        unread_count=unread,
        unread_by_group=UnreadByGroup(**{g.value: n for g, n in unread_by_group.items()}),
        items=[_out(n) for n in items],
    )


@router.post("/notifications/read-all", status_code=status.HTTP_204_NO_CONTENT)
def mark_all_read(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    service.mark_all_read(db, user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/notifications/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT)
def mark_read(
    notification_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    service.mark_read(db, user.id, notification_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _preferences(db: Session, user: User) -> NotificationPreferences:
    disabled = service.disabled_types(db, user.id)
    return NotificationPreferences(
        push=[PushPreference(type=t, enabled=t.value not in disabled) for t in NotificationType]
    )


@router.get("/users/me/notification-preferences", response_model=NotificationPreferences)
def get_preferences(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> NotificationPreferences:
    return _preferences(db, user)


@router.put("/users/me/notification-preferences", response_model=NotificationPreferences)
def put_preferences(
    data: NotificationPreferences,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationPreferences:
    """Kapatılan türde push gitmez, uygulama içi bildirim yine oluşur (US-38)."""
    service.set_preferences(db, user.id, {p.type: p.enabled for p in data.push})
    return _preferences(db, user)


@router.post("/users/me/push-tokens", status_code=status.HTTP_204_NO_CONTENT)
def register_push_token(
    data: PushTokenRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    service.register_token(db, user.id, data.token, data.platform)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/users/me/push-tokens/{push_token}", status_code=status.HTTP_204_NO_CONTENT)
def delete_push_token(
    push_token: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    service.remove_token(db, user.id, push_token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
