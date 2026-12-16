"""US-45: haksız no-show'a itiraz (FR-27.3, FR-36.3, FR-57.1 – FR-57.4, NFR-20)."""

from datetime import timedelta

import pytest
from sqlalchemy import text

from app.schemas.common import ISTANBUL

from .conftest import API, assert_problem, me, notifications, of_type, rated_activity

QUEUE = f"{API}/moderation/queue"


@pytest.fixture
def moderator(client, people, session_factory) -> str:
    people.add("Moderatör")
    with session_factory() as db:
        db.execute(
            text("UPDATE users SET role = 'moderator' WHERE email = :e"),
            {"e": people.emails["Moderatör"]},
        )
        db.commit()
    return "Moderatör"


def _no_show(activity, name="Ali"):
    current = activity()
    current.finish()
    assert current.mark({name: "no_show"}).status_code == 200
    return current


def _decide(client, people, moderator, dispute_id, decision, reason=None):
    return client.post(
        f"{API}/moderation/disputes/{dispute_id}/decision",
        json={"decision": decision, "reason": reason},
        headers=people.h(moderator),
    )


def _queue(client, people, moderator, **params) -> list[dict]:
    response = client.get(QUEUE, params=params, headers=people.h(moderator))
    assert response.status_code == 200, response.text
    return response.json()["items"]


def test_us45_s1_notified_and_can_dispute_until_the_window_closes(
    client, people, activity, moderator
):
    current = _no_show(activity)

    marked = of_type(notifications(client, people, "Ali"), "marked_no_show")
    assert len(marked) == 1
    closes = (current.end + timedelta(hours=72)).astimezone(ISTANBUL)
    assert f"{closes.day} {closes:%b %Y, %H:%M}" in marked[0]["body"]
    assert marked[0]["target"]["listingId"] == current.id

    response = current.dispute("Ali")

    assert response.status_code == 201, response.text
    dispute = response.json()
    assert dispute["status"] == "pending"
    assert dispute["listingId"] == current.id
    [item] = _queue(client, people, moderator, kind="no_show_dispute")
    assert item["subject"]["type"] == "no_show"
    assert item["subject"]["id"] == dispute["id"]
    assert "Oradaydım" in item["subject"]["preview"]
    assert item["concernedUser"]["displayName"] == "Ali"
    assert item["availableActions"] == ["accept", "reject"]


def test_only_a_no_show_can_dispute_once_before_the_window_closes(client, people, activity):
    current = _no_show(activity)

    assert_problem(current.dispute("Bora"), 403, "FORBIDDEN")
    assert_problem(current.dispute("Ali", "kısa"), 422, "VALIDATION_FAILED")
    assert current.dispute("Ali").status_code == 201
    assert_problem(current.dispute("Ali"), 409, "DISPUTE_ALREADY_EXISTS")


def test_dispute_is_refused_after_the_window_closes(activity):
    current = _no_show(activity)
    current.close_window()

    assert_problem(current.dispute("Ali"), 409, "RATING_WINDOW_CLOSED")


def test_us45_s2_accepted_dispute_removes_the_no_show_even_after_the_window(
    client, people, activity, moderator
):
    rated_activity(activity, "Ali", [5, 5, 5])
    current = activity(organizer="Ece", participants=("Ali", "Bora"))
    current.finish()
    current.mark({"Ali": "no_show"})
    dispute = current.dispute("Ali").json()
    assert me(client, people, "Ali")["trust"]["score"] == 4.5
    current.close_window()

    response = _decide(client, people, moderator, dispute["id"], "accept")

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "accepted"
    assert me(client, people, "Ali")["trust"]["score"] == 5.0
    attendance = client.get(
        f"{API}/listings/{current.id}/attendance", headers=people.h("Ece")
    ).json()
    assert {e["user"]["displayName"]: e["status"] for e in attendance["entries"]} == {
        "Ali": "attended",
        "Bora": "attended",
    }
    decided = of_type(notifications(client, people, "Ali"), "dispute_decided")
    assert len(decided) == 1 and decided[0]["title"] == "Dispute accepted"
    assert _queue(client, people, moderator, kind="no_show_dispute") == []
    [resolved] = _queue(client, people, moderator, kind="no_show_dispute", status="resolved")
    assert resolved["decision"] == "accept"
    audit = client.get(f"{API}/moderation/audit-log", headers=people.h(moderator)).json()
    assert audit["items"][0]["action"] == "dispute_accept"
    assert audit["items"][0]["targetId"] == dispute["id"]

    response = _decide(client, people, moderator, dispute["id"], "reject")
    assert_problem(response, 409, "INVALID_REQUEST_STATE")


def test_accepted_dispute_during_the_window_lets_the_user_rate(client, people, activity, moderator):
    current = _no_show(activity)
    dispute = current.dispute("Ali").json()
    current.finalize()
    assert_problem(current.rate("Ali", "Bora"), 403, "NOT_AN_ATTENDEE")

    _decide(client, people, moderator, dispute["id"], "accept")

    assert current.rate("Ali", "Bora").status_code == 201


def test_us45_s3_rejected_dispute_keeps_the_no_show(client, people, activity, moderator):
    current = _no_show(activity)
    dispute = current.dispute("Ali").json()

    response = _decide(client, people, moderator, dispute["id"], "reject", "Katılmadığı görüldü.")

    assert response.json()["status"] == "rejected"
    attendance = client.get(
        f"{API}/listings/{current.id}/attendance", headers=people.h("Ece")
    ).json()
    assert {e["user"]["displayName"]: e["status"] for e in attendance["entries"]}["Ali"] == (
        "no_show"
    )
    [decided] = of_type(notifications(client, people, "Ali"), "dispute_decided")
    assert decided["title"] == "Dispute rejected"
    assert "Katılmadığı görüldü." in decided["body"]


def test_only_moderators_decide_disputes(client, people, activity):
    current = _no_show(activity)
    dispute = current.dispute("Ali").json()

    assert_problem(_decide(client, people, "Ece", dispute["id"], "accept"), 403, "FORBIDDEN")


def test_generic_case_decision_is_not_used_for_disputes(client, people, activity, moderator):
    current = _no_show(activity)
    current.dispute("Ali")
    [item] = _queue(client, people, moderator, kind="no_show_dispute")

    response = client.post(
        f"{API}/moderation/cases/{item['id']}/decision",
        json={"action": "restore", "reason": "x"},
        headers=people.h(moderator),
    )

    assert_problem(response, 409, "INVALID_REQUEST_STATE")


def test_organizer_correction_closes_the_pending_dispute(client, people, activity, moderator):
    current = _no_show(activity)
    dispute = current.dispute("Ali").json()

    assert current.mark({"Ali": "attended"}).status_code == 200

    assert _queue(client, people, moderator, kind="no_show_dispute") == []
    response = _decide(client, people, moderator, dispute["id"], "reject")
    assert_problem(response, 409, "INVALID_REQUEST_STATE")
