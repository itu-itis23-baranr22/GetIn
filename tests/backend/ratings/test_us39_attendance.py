"""US-39: yoklama (FR-27.2, FR-33.1 – FR-33.3, FR-34.1, FR-34.3, FR-37.1)."""

from datetime import timedelta

from .conftest import (
    LISTINGS,
    assert_problem,
    listing_status,
    notifications,
    of_type,
    run_job,
    user_id,
)


def test_us39_s1_activity_completed_and_organizer_asked_to_mark(
    client, people, activity, session_factory
):
    current = activity()
    current.clock.current = current.end - timedelta(minutes=1)
    run_job(session_factory)
    assert listing_status(session_factory, current.id) == "full"  # kapasite dolu, bitmedi

    current.finish()
    run_job(session_factory)

    assert listing_status(session_factory, current.id) == "completed"
    detail = client.get(f"{LISTINGS}/{current.id}", headers=people.h("Ali")).json()
    assert detail["status"] == "completed"
    reminders = [
        item
        for item in of_type(notifications(client, people, "Ece"), "activity_reminder")
        if item["title"] == "Mark attendance"
    ]
    assert len(reminders) == 1
    assert reminders[0]["target"]["listingId"] == current.id

    run_job(session_factory)  # ikinci çalışma aynı hatırlatmayı tekrar göndermez
    reminders = [
        item
        for item in of_type(notifications(client, people, "Ece"), "activity_reminder")
        if item["title"] == "Mark attendance"
    ]
    assert len(reminders) == 1


def test_attendance_lists_approved_participants_as_unmarked_until_final(client, people, activity):
    current = activity()
    current.finish()

    response = client.get(f"{LISTINGS}/{current.id}/attendance", headers=people.h("Ece"))

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["finalized"] is False
    assert [(e["user"]["displayName"], e["status"]) for e in body["entries"]] == [
        ("Ali", "unmarked"),
        ("Bora", "unmarked"),
        ("Can", "unmarked"),
    ]


def test_us39_s2_no_show_cannot_rate_or_be_rated(client, people, activity):
    current = activity()
    current.finish()

    response = current.mark({"Bora": "no_show", "Ali": "attended"})

    assert response.status_code == 200, response.text
    statuses = {e["user"]["displayName"]: e["status"] for e in response.json()["entries"]}
    assert statuses == {"Ali": "attended", "Bora": "no_show", "Can": "unmarked"}

    current.finalize()
    assert_problem(current.rate("Bora", "Ali"), 403, "NOT_AN_ATTENDEE")
    body = assert_problem(current.rate("Ali", "Bora"), 422, "VALIDATION_FAILED")
    assert body["errors"][0]["field"] == "rateeId"
    assert_problem(current.tasks("Bora"), 403, "NOT_AN_ATTENDEE")
    names = [a["user"]["displayName"] for a in current.tasks("Ali").json()["attendees"]]
    assert names == ["Ece", "Can"]


def test_us39_s3_unmarked_participants_count_as_attended(client, people, activity, session_factory):
    current = activity()
    current.finish()
    current.mark({"Ali": "attended"})

    current.finalize()
    body = client.get(f"{LISTINGS}/{current.id}/attendance", headers=people.h("Ece")).json()

    assert body["finalized"] is True
    assert {e["status"] for e in body["entries"]} == {"attended"}
    tasks = current.tasks("Can").json()
    assert tasks["windowOpen"] is True
    assert [a["user"]["displayName"] for a in tasks["attendees"]] == ["Ece", "Ali", "Bora"]

    run_job(session_factory)
    run_job(session_factory)
    for name in ("Ece", "Ali", "Bora", "Can"):
        opened = of_type(notifications(client, people, name), "rating_window_opened")
        assert len(opened) == 1, name


def test_marking_is_possible_only_within_24_hours_after_the_end(client, people, activity):
    current = activity()
    current.clock.current = current.start + timedelta(minutes=30)  # sürüyor
    assert_problem(current.mark({"Ali": "no_show"}), 409, "ATTENDANCE_WINDOW_CLOSED")

    current.clock.current = current.end + timedelta(hours=23, minutes=59)
    assert current.mark({"Ali": "no_show"}).status_code == 200

    current.finalize()
    assert_problem(current.mark({"Ali": "attended"}), 409, "ATTENDANCE_WINDOW_CLOSED")


def test_only_the_organizer_marks_attendance(client, people, activity):
    current = activity()
    current.finish()

    assert_problem(current.mark({"Bora": "no_show"}, by="Ali"), 403, "FORBIDDEN")
    response = client.get(f"{LISTINGS}/{current.id}/attendance", headers=people.h("Ali"))
    assert_problem(response, 403, "FORBIDDEN")


def test_only_approved_participants_can_be_marked(client, people, activity):
    current = activity()
    people.add("Deniz")
    current.user_ids["Deniz"] = user_id(client, people, "Deniz")
    current.finish()

    body = assert_problem(current.mark({"Deniz": "no_show"}), 422, "VALIDATION_FAILED")
    assert body["errors"][0]["field"] == "entries.0.userId"

    response = client.put(
        f"{LISTINGS}/{current.id}/attendance",
        json={
            "entries": [
                {"userId": current.user_ids["Ali"], "status": "attended"},
                {"userId": current.user_ids["Ali"], "status": "no_show"},
            ]
        },
        headers=people.h("Ece"),
    )
    body = assert_problem(response, 422, "VALIDATION_FAILED")
    assert body["errors"][0]["field"] == "entries.1.userId"


def test_a_cancelled_activity_has_no_attendance(client, people, activity):
    current = activity()
    response = client.post(f"{LISTINGS}/{current.id}/cancel", headers=people.h("Ece"))
    assert response.status_code == 200, response.text
    current.finish()

    assert_problem(current.mark({"Ali": "no_show"}), 409, "ATTENDANCE_WINDOW_CLOSED")
    current.finalize()
    assert_problem(current.rate("Ali", "Bora"), 409, "RATING_WINDOW_CLOSED")
