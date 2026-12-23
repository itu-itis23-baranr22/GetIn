"""#165: notification groups (`group` filter, `group` field, `unreadByGroup`).

Notifications are written straight into the database, one per type, so every group has rows.
"""

import uuid

import pytest
from sqlalchemy import event

from app.models.notification import (
    GROUP_OF,
    NOTIFICATION_GROUPS,
    Notification,
    NotificationGroup,
    NotificationType,
)
from app.schemas.notification import UnreadByGroup

from .conftest import API, NOTIFICATIONS, assert_problem, notifications

GROUPS = [g.value for g in NotificationGroup]


def user_id(client, headers) -> uuid.UUID:
    response = client.get(f"{API}/users/me", headers=headers)
    assert response.status_code == 200, response.text
    return uuid.UUID(response.json()["id"])


def add(session_factory, clock, owner: uuid.UUID, types, read: bool = False) -> None:
    """One notification per type, each one second newer than the previous."""
    with session_factory() as db:
        for type_ in types:
            clock.advance(seconds=1)
            db.add(
                Notification(
                    user_id=owner,
                    type=NotificationType(type_).value,
                    title="Title",
                    body=f"about {type_}",
                    read_at=clock.current if read else None,
                    created_at=clock.current,
                )
            )
        db.commit()


@pytest.fixture
def deniz(client, people, clock, session_factory):
    """Deniz has one unread notification of every type (oldest first in enum order)."""
    headers = people.add("Deniz")
    add(session_factory, clock, user_id(client, headers), NotificationType)
    return headers


# ---------------------------------------------------------------- the groups


def test_every_type_is_in_exactly_one_group():
    grouped = [t for members in NOTIFICATION_GROUPS.values() for t in members]

    assert sorted(grouped) == sorted(NotificationType)  # each type once, none missing
    assert set(NOTIFICATION_GROUPS) == set(NotificationGroup)
    assert set(GROUP_OF) == {t.value for t in NotificationType}


def test_unread_by_group_has_a_field_per_group():
    assert set(UnreadByGroup.model_fields) == set(GROUPS)


# ---------------------------------------------------------------- filter


@pytest.mark.parametrize("group", GROUPS)
def test_each_group_returns_only_its_types(client, deniz, group):
    page = notifications(client, deniz, group=group, pageSize=100)
    expected = {t.value for t in NOTIFICATION_GROUPS[NotificationGroup(group)]}

    assert {n["type"] for n in page["items"]} == expected
    assert page["totalItems"] == len(expected)
    assert {n["group"] for n in page["items"]} == {group}


def test_every_item_has_its_group(client, deniz):
    page = notifications(client, deniz, pageSize=100)

    assert page["totalItems"] == len(NotificationType)
    assert all(n["group"] == GROUP_OF[n["type"]] for n in page["items"])


def test_pagination_inside_a_group(client, deniz):
    """`requests` has 8 types; other groups' notifications in between must not shift pages."""
    expected = [t.value for t in reversed(NOTIFICATION_GROUPS[NotificationGroup.REQUESTS])]
    newest_first = [
        n["type"] for n in notifications(client, deniz, group="requests", pageSize=100)["items"]
    ]
    assert sorted(newest_first) == sorted(expected)

    pages = [notifications(client, deniz, group="requests", page=p, pageSize=3) for p in (1, 2, 3)]

    assert [len(p["items"]) for p in pages] == [3, 3, 2]
    assert all(p["totalItems"] == 8 and p["pageSize"] == 3 for p in pages)
    assert [n["type"] for p in pages for n in p["items"]] == newest_first
    assert notifications(client, deniz, group="requests", page=4, pageSize=3)["items"] == []


def test_unread_only_with_a_group(client, people, clock, session_factory):
    headers = people.add("Deniz")
    owner = user_id(client, headers)
    add(session_factory, clock, owner, ["new_message", "new_message"], read=True)
    add(session_factory, clock, owner, ["new_message", "join_request_received"])

    page = notifications(client, headers, group="messages", unreadOnly="true")

    assert [(n["type"], n["readAt"]) for n in page["items"]] == [("new_message", None)]
    assert page["totalItems"] == 1
    assert notifications(client, headers, group="messages")["totalItems"] == 3


@pytest.mark.parametrize("value", ["unknown", "Requests", ""])
def test_unknown_group_is_rejected(client, deniz, value):
    body = assert_problem(
        client.get(NOTIFICATIONS, params={"group": value}, headers=deniz), 422, "VALIDATION_FAILED"
    )
    assert [e["field"] for e in body["errors"]] == ["group"]


def test_filter_is_applied_in_the_database(client, deniz, session_factory):
    """The page query has the type filter, so the database returns only that group's rows."""
    statements: list[str] = []
    engine = session_factory.kw["bind"]

    def record(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    try:
        notifications(client, deniz, group="ratings")
    finally:
        event.remove(engine, "before_cursor_execute", record)

    on_notifications = [s for s in statements if "FROM notifications" in s]
    page_query = [s for s in on_notifications if "LIMIT" in s]
    assert page_query and all(" IN " in s for s in page_query)
    # total, one GROUP BY for the unread counts, the page: three queries on notifications
    assert len(on_notifications) == 3
    assert sum("GROUP BY" in s for s in on_notifications) == 1


# ---------------------------------------------------------------- unreadByGroup


def test_unread_by_group(client, deniz):
    page = notifications(client, deniz, group="messages", unreadOnly="true")

    assert page["unreadByGroup"] == {
        "requests": 8,
        "activities": 6,
        "messages": 1,
        "ratings": 3,
        "account": 7,
    }
    # unreadCount stays the count of all unread notifications, whatever the filter.
    assert page["unreadCount"] == len(NotificationType) == sum(page["unreadByGroup"].values())


def test_unread_by_group_goes_down_when_read(client, deniz):
    [message] = notifications(client, deniz, group="messages")["items"]
    rating = notifications(client, deniz, group="ratings")["items"][0]

    for item in (message, rating):
        response = client.post(f"{NOTIFICATIONS}/{item['id']}/read", headers=deniz)
        assert response.status_code == 204

    page = notifications(client, deniz)
    assert page["unreadByGroup"]["messages"] == 0
    assert page["unreadByGroup"]["ratings"] == 2
    assert page["unreadByGroup"]["requests"] == 8
    assert page["unreadCount"] == len(NotificationType) - 2

    assert client.post(f"{NOTIFICATIONS}/read-all", headers=deniz).status_code == 204
    page = notifications(client, deniz)
    assert page["unreadByGroup"] == dict.fromkeys(GROUPS, 0) and page["unreadCount"] == 0


def test_unread_counts_are_per_user(client, deniz, people, clock, session_factory):
    other = people.add("Ece")
    add(session_factory, clock, user_id(client, other), ["new_message"])

    assert notifications(client, other)["unreadByGroup"] == {
        **dict.fromkeys(GROUPS, 0),
        "messages": 1,
    }
    assert notifications(client, deniz)["unreadByGroup"]["messages"] == 1
