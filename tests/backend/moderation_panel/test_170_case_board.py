"""#170: a moderator reads the board of an open case (read only), and deleted board messages
can still be reported for 7 days after they were sent."""

import uuid
from datetime import timedelta

import pytest

from app.models.moderation import ModerationCaseRecord

from .conftest import (
    API,
    LISTINGS,
    assert_problem,
    board,
    decide,
    joined,
    new_listing,
    posted,
    queue,
    report,
)


def case_board(client, headers, case_id, **params):
    return client.get(f"{API}/moderation/cases/{case_id}/board", params=params, headers=headers)


def board_ok(client, headers, case_id, **params) -> dict:
    response = case_board(client, headers, case_id, **params)
    assert response.status_code == 200, response.text
    return response.json()


def delete(client, headers, item, message):
    response = client.delete(f"{board(item['id'])}/{message['id']}", headers=headers)
    assert response.status_code == 204, response.text


def audit(client, headers) -> list[dict]:
    response = client.get(f"{API}/moderation/audit-log", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["items"]


@pytest.fixture
def scene(client, people):
    """Ece organizer, Ali and Veli approved; Ali's message is reported by Ece."""
    organizer = people.add("Ece")
    item = new_listing(client, organizer, joinMode="open")
    ali, veli = people.add("Ali"), people.add("Veli")
    joined(client, ali, item["id"])
    joined(client, veli, item["id"])
    message = posted(client, ali, item["id"], "Herkes çok yavaş, sinir bozucu.")
    return organizer, ali, veli, item, message


def reported_case(client, moderator, reporter, message) -> dict:
    assert report(client, reporter, "message", message["id"]).status_code == 201
    [case] = [c for c in queue(client, moderator) if c["subject"]["id"] == message["id"]]
    return case


# ---------------------------------------------------------------- access


def test_moderator_reads_the_board_of_an_open_message_case(client, people, moderator, scene):
    organizer, ali, _, item, message = scene
    reply = posted(client, organizer, item["id"], "Lütfen kibar olalım.")
    case = reported_case(client, moderator, organizer, message)

    page = board_ok(client, moderator, case["id"])

    assert page["caseId"] == case["id"]
    assert page["listing"] == {"id": item["id"], "title": item["title"]}
    assert [(m["id"], m["status"], m["highlighted"]) for m in page["items"]] == [
        (message["id"], "visible", True),
        (reply["id"], "visible", False),
    ]
    first = page["items"][0]
    assert first["body"] == "Herkes çok yavaş, sinir bozucu."
    assert first["author"]["displayName"] == "Ali"
    assert first["deletedAt"] is None
    assert page["nextCursor"] is None


def test_board_of_a_listing_case(client, people, moderator):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, joinMode="open", description="Salak olan gelmesin.")
    posted(client, organizer, item["id"], "Duyuru")
    [case] = queue(client, moderator)
    assert case["subject"]["type"] == "listing"

    page = board_ok(client, moderator, case["id"])

    assert page["listing"]["id"] == item["id"]
    assert [(m["body"], m["highlighted"]) for m in page["items"]] == [("Duyuru", False)]


def test_closed_case_gets_409(client, people, moderator, scene):
    organizer, *_, message = scene
    case = reported_case(client, moderator, organizer, message)
    assert decide(client, moderator, case["id"], "restore", "İhlal yok.").status_code == 200

    body = assert_problem(case_board(client, moderator, case["id"]), 409, "CASE_CLOSED")

    assert "resolved" in body["detail"]


def test_only_moderators(client, people, moderator, scene):
    organizer, ali, *_, message = scene
    case = reported_case(client, moderator, organizer, message)

    for headers in (organizer, ali):
        assert_problem(case_board(client, headers, case["id"]), 403, "FORBIDDEN")
    assert_problem(case_board(client, {}, case["id"]), 401, "UNAUTHENTICATED")


def test_unknown_case(client, moderator):
    assert_problem(case_board(client, moderator, uuid.uuid4()), 404, "NOT_FOUND")


def test_user_report_case_has_no_board(client, people, moderator):
    ali, veli = people.add("Ali"), people.add("Veli")
    veli_id = client.get(f"{API}/users/me", headers=veli).json()["id"]
    report(client, ali, "user", veli_id)
    [case] = queue(client, moderator)

    body = assert_problem(case_board(client, moderator, case["id"]), 404, "NOT_FOUND")

    assert "no message board" in body["detail"]


@pytest.mark.parametrize(
    "kind,content_type",
    [("flagged_content", "bio"), ("club_request", "club"), ("no_show_dispute", "no_show")],
)
def test_other_case_types_have_no_board(
    client, moderator, session_factory, clock, kind, content_type
):
    case_id = uuid.uuid4()
    with session_factory() as db:
        db.add(
            ModerationCaseRecord(
                id=case_id,
                kind=kind,
                content_type=content_type,
                content_id=uuid.uuid4(),
                reason="other",
                source="report",
                status="open",
                created_at=clock.current,
            )
        )
        db.commit()

    assert_problem(case_board(client, moderator, case_id), 404, "NOT_FOUND")
    assert audit(client, moderator) == []  # nothing is logged for a failed call


# ---------------------------------------------------------------- statuses


def test_deleted_hidden_and_removed_messages_are_shown(
    client, people, moderator, scene, session_factory, clock
):
    organizer, ali, veli, item, message = scene
    clock.advance(seconds=1)
    deleted = posted(client, veli, item["id"], "Yanlış yazdım")
    delete(client, veli, item, deleted)
    clock.advance(seconds=1)
    hidden = posted(client, veli, item["id"], "Salak gibi davranmayın.")  # flagged: under review
    assert hidden["moderationStatus"] == "under_review"
    clock.advance(seconds=1)
    removed = posted(client, ali, item["id"], "Spam spam")
    removal = reported_case(client, moderator, organizer, removed)
    assert decide(client, moderator, removal["id"], "remove").status_code == 200

    case = reported_case(client, moderator, organizer, message)
    items = board_ok(client, moderator, case["id"])["items"]

    assert [(m["id"], m["status"], m["highlighted"]) for m in items] == [
        (message["id"], "visible", True),
        (deleted["id"], "deleted", False),
        (hidden["id"], "hidden", False),
        (removed["id"], "removed", False),
    ]
    by_id = {m["id"]: m for m in items}
    assert by_id[deleted["id"]]["body"] == "Yanlış yazdım"
    assert by_id[deleted["id"]]["deletedAt"] is not None
    assert by_id[hidden["id"]]["body"] == "Salak gibi davranmayın."
    assert by_id[removed["id"]]["deletedAt"] is None
    # The normal board still hides them from members.
    members_view = client.get(board(item["id"]), headers=organizer).json()["items"]
    assert deleted["id"] not in {m["id"] for m in members_view}


def test_paging_like_the_board(client, people, moderator, scene):
    organizer, ali, _, item, message = scene
    for n in range(4):
        posted(client, ali, item["id"], f"Mesaj {n}")
    case = reported_case(client, moderator, organizer, message)

    first = board_ok(client, moderator, case["id"], limit=2)
    second = board_ok(client, moderator, case["id"], limit=2, after=first["nextCursor"])
    third = board_ok(client, moderator, case["id"], limit=2, after=second["nextCursor"])

    bodies = [m["body"] for p in (first, second, third) for m in p["items"]]
    assert bodies == ["Herkes çok yavaş, sinir bozucu.", "Mesaj 0", "Mesaj 1", "Mesaj 2", "Mesaj 3"]
    assert third["nextCursor"] is None
    response = case_board(client, moderator, case["id"], after=str(uuid.uuid4()))
    assert_problem(response, 422, "VALIDATION_FAILED")


# ---------------------------------------------------------------- audit


def test_each_view_is_in_the_audit_log(client, people, moderator, scene):
    organizer, *_, item, message = scene
    case = reported_case(client, moderator, organizer, message)

    board_ok(client, moderator, case["id"])
    board_ok(client, moderator, case["id"], limit=1)

    entries = audit(client, moderator)
    assert [(e["action"], e["targetType"], e["targetId"], e["reason"]) for e in entries] == [
        ("view_board", "listing", item["id"], f"case {case['id']}")
    ] * 2
    assert entries[0]["moderator"]["displayName"] == "Moderatör"


def test_failed_views_are_not_logged(client, people, moderator, scene):
    organizer, *_, message = scene
    case = reported_case(client, moderator, organizer, message)
    decide(client, moderator, case["id"], "restore", "İhlal yok.")

    case_board(client, moderator, case["id"])

    assert [e["action"] for e in audit(client, moderator)] == ["restore"]


# ---------------------------------------------------------------- read only


def test_moderator_cannot_write_on_the_board(client, people, moderator, scene):
    organizer, *_, item, message = scene
    case = reported_case(client, moderator, organizer, message)
    board_ok(client, moderator, case["id"])

    response = client.post(board(item["id"]), json={"body": "Moderatör burada"}, headers=moderator)
    assert_problem(response, 403, "BOARD_ACCESS_DENIED")
    response = client.delete(f"{board(item['id'])}/{message['id']}", headers=moderator)
    assert_problem(response, 403, "BOARD_ACCESS_DENIED")
    assert_problem(client.get(board(item["id"]), headers=moderator), 403, "BOARD_ACCESS_DENIED")
    assert len(board_ok(client, moderator, case["id"])["items"]) == 1


# ---------------------------------------------------------------- reporting deleted messages


def test_deleted_message_can_be_reported_within_7_days(client, people, moderator, scene, clock):
    organizer, ali, veli, item, message = scene
    delete(client, ali, item, message)
    clock.advance(days=7, seconds=-1)

    response = report(client, people.h("Ece"), "message", message["id"])

    assert response.status_code == 201, response.text
    moderator = people.h("Moderatör")  # the 24 h token of the fixture has expired
    [case] = queue(client, moderator)
    items = board_ok(client, moderator, case["id"])["items"]
    assert [(m["status"], m["highlighted"]) for m in items] == [("deleted", True)]
    # The same user still cannot report it twice; another member can.
    assert_problem(report(client, people.h("Ece"), "message", message["id"]), 409, "ALREADY_EXISTS")
    assert report(client, people.h("Veli"), "message", message["id"]).status_code == 201


@pytest.mark.parametrize("after", [timedelta(days=7), timedelta(days=8)])
def test_deleted_message_cannot_be_reported_after_7_days(client, people, scene, clock, after):
    _, ali, _, item, message = scene
    delete(client, ali, item, message)
    clock.current += after

    response = report(client, people.h("Ece"), "message", message["id"])

    assert_problem(response, 404, "NOT_FOUND")


def test_the_7_days_count_from_sending(client, people, scene, clock):
    """Deleting late does not extend the window."""
    _, ali, _, item, message = scene
    clock.advance(hours=2)
    delete(client, ali, item, message)
    clock.advance(days=7, hours=-2)

    assert_problem(report(client, people.h("Ece"), "message", message["id"]), 404, "NOT_FOUND")


def test_deleted_message_only_by_board_members(client, people, scene):
    _, ali, _, item, message = scene
    delete(client, ali, item, message)
    stranger = people.add("Zeynep")

    assert_problem(report(client, stranger, "message", message["id"]), 404, "NOT_FOUND")


def test_removed_message_cannot_be_reported(client, people, moderator, scene):
    organizer, ali, veli, item, message = scene
    case = reported_case(client, moderator, organizer, message)
    assert decide(client, moderator, case["id"], "remove").status_code == 200

    body = assert_problem(
        report(client, veli, "message", message["id"]), 409, "INVALID_REQUEST_STATE"
    )

    assert body["detail"] == "A moderator has already removed this message."
    assert queue(client, moderator) == []


def test_listing_reports_are_unchanged(client, people, moderator):
    organizer = people.add("Ece")
    item = new_listing(client, organizer)
    ali = people.add("Ali")

    assert report(client, ali, "listing", item["id"]).status_code == 201
    assert client.get(f"{LISTINGS}/{item['id']}", headers=ali).status_code == 200
