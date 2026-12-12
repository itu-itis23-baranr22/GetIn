"""Moderasyon paneli testleri (#51). Mesaj panosu testlerinin fixture'larını kullanır."""

import pytest
from sqlalchemy import text

from ..auth.conftest import PASSWORD, login
from ..board import conftest as board_fixtures
from ..board.conftest import (
    API,
    LISTINGS,
    act,
    assert_problem,
    board,
    joined,
    new_listing,
    posted,
    read,
)

client = board_fixtures.client
clock = board_fixtures.clock
session_factory = board_fixtures.session_factory
seed_categories = board_fixtures.seed_categories
keyword_moderation = board_fixtures.keyword_moderation
people = board_fixtures.people

__all__ = [
    "API",
    "LISTINGS",
    "PASSWORD",
    "act",
    "assert_problem",
    "board",
    "joined",
    "login",
    "new_listing",
    "posted",
    "read",
]

QUEUE = f"{API}/moderation/queue"


@pytest.fixture
def moderator(client, people, session_factory) -> dict[str, str]:
    headers = people.add("Moderatör")
    with session_factory() as db:
        db.execute(
            text("UPDATE users SET role = 'moderator' WHERE email = :e"),
            {"e": people.emails["Moderatör"]},
        )
        db.commit()
    return headers


def report(client, headers, target_type, target_id, reason="harassment", comment=None):
    return client.post(
        f"{API}/reports",
        json={
            "targetType": target_type,
            "targetId": target_id,
            "reason": reason,
            "comment": comment,
        },
        headers=headers,
    )


def queue(client, headers, **params) -> list[dict]:
    response = client.get(QUEUE, params=params, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["items"]


def decide(client, headers, case_id, action, reason="Kurallara aykırı."):
    return client.post(
        f"{API}/moderation/cases/{case_id}/decision",
        json={"action": action, "reason": reason},
        headers=headers,
    )


def notification_types(client, headers) -> list[str]:
    return [n["type"] for n in client.get(f"{API}/notifications", headers=headers).json()["items"]]


def audit_actions(client, headers) -> list[str]:
    response = client.get(f"{API}/moderation/audit-log", headers=headers)
    assert response.status_code == 200, response.text
    return [entry["action"] for entry in response.json()["items"]]
