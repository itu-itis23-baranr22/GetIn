"""Bildirim testleri (#42). Katılım testlerinin fixture'larını kullanır."""

import pytest

from app.core import clock as app_clock
from app.services import notification_service
from app.services.push import PushMessage

from ..participation import conftest as participation_fixtures
from ..participation.conftest import (
    API,
    LISTINGS,
    act,
    assert_problem,
    joined,
    new_listing,
    starts_in,
)

client = participation_fixtures.client
clock = participation_fixtures.clock
session_factory = participation_fixtures.session_factory
seed_categories = participation_fixtures.seed_categories
keyword_moderation = participation_fixtures.keyword_moderation
people = participation_fixtures.people

__all__ = ["API", "LISTINGS", "act", "assert_problem", "joined", "new_listing", "starts_in"]

NOTIFICATIONS = f"{API}/notifications"


class FakePushSender:
    def __init__(self) -> None:
        self.sent: list[PushMessage] = []
        self.fail = False

    def send(self, message: PushMessage) -> None:
        if self.fail:
            raise RuntimeError("push service unavailable")
        self.sent.append(message)


@pytest.fixture
def push() -> FakePushSender:
    return FakePushSender()


def notifications(client, headers, **params) -> dict:
    response = client.get(NOTIFICATIONS, params=params, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def types(client, headers) -> list[str]:
    return [n["type"] for n in notifications(client, headers)["items"]]


def deliver(session_factory, push) -> int:
    with session_factory() as db:
        return notification_service.deliver_pending_pushes(db, push, app_clock.now())


def remind(session_factory) -> int:
    with session_factory() as db:
        return notification_service.send_reminders(db, app_clock.now())


def register_device(client, headers, token="ExponentPushToken[abc]", platform="android"):
    response = client.post(
        f"{API}/users/me/push-tokens", json={"token": token, "platform": platform}, headers=headers
    )
    assert response.status_code == 204, response.text
