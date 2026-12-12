"""Bildirim şemaları (API sözleşmesi: Notification, NotificationPage, NotificationPreferences,
PushTokenRequest; FR-27, FR-28)."""

import uuid
from typing import Literal

from pydantic import Field

from app.models.notification import NotificationType
from app.schemas.common import CamelModel, IstanbulDateTime


class NotificationTarget(CamelModel):
    listing_id: uuid.UUID | None = None
    club_id: uuid.UUID | None = None
    join_request_id: uuid.UUID | None = None


class NotificationOut(CamelModel):
    id: uuid.UUID
    type: NotificationType
    title: str
    body: str
    target: NotificationTarget
    read_at: IstanbulDateTime | None
    created_at: IstanbulDateTime


class NotificationPage(CamelModel):
    page: int
    page_size: int
    total_items: int
    unread_count: int
    items: list[NotificationOut]


class PushPreference(CamelModel):
    type: NotificationType
    enabled: bool


class NotificationPreferences(CamelModel):
    """Listede olmayan türler açık kalır."""

    push: list[PushPreference]


class PushTokenRequest(CamelModel):
    token: str = Field(min_length=1, max_length=200)
    platform: Literal["android", "ios"]
