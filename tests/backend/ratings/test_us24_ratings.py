"""US-24: diğer katılımcıları puanlama (FR-34.1 – FR-34.3, FR-35.1)."""

from datetime import timedelta

from .conftest import API, assert_problem, me


def test_us24_s1_rate_after_the_activity(activity):
    current = activity()
    current.finalize()

    response = current.rate("Ali", "Bora", 4)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["rateeId"] == current.user_ids["Bora"]
    assert body["stars"] == 4
    tasks = {
        a["user"]["displayName"]: a["ratedByMe"] for a in current.tasks("Ali").json()["attendees"]
    }
    assert tasks == {"Ece": False, "Bora": True, "Can": False}


def test_participants_rate_the_organizer_and_the_organizer_rates_them(activity):
    current = activity()
    current.finalize()

    assert current.rate("Ali", "Ece", 5).status_code == 201
    assert current.rate("Ece", "Ali", 5).status_code == 201


def test_us24_s5_no_rating_before_attendance_is_final(activity):
    current = activity()
    current.finish(after=timedelta(hours=2))

    body = assert_problem(current.rate("Ali", "Bora"), 409, "RATING_WINDOW_CLOSED")
    assert "attendance is final" in body["detail"]
    tasks = current.tasks("Ali").json()
    assert tasks["windowOpen"] is False
    assert tasks["attendees"] == []


def test_no_rating_before_or_during_the_activity(activity):
    current = activity()
    assert_problem(current.rate("Ali", "Bora"), 409, "RATING_WINDOW_CLOSED")
    current.clock.current = current.start + timedelta(minutes=10)
    assert_problem(current.rate("Ali", "Bora"), 409, "RATING_WINDOW_CLOSED")


def test_us24_s2_blind_rating_window(client, people, activity):
    current = activity(organizer="Ece", participants=("Ali", "Bora", "Can", "Deniz"))
    current.finalize()
    for rater in ("Ali", "Bora", "Can"):
        assert current.rate(rater, "Deniz", 5).status_code == 201
    assert current.rate("Deniz", "Ali", 4).status_code == 201

    # Pencere açıkken Deniz aldığı puanları göremez; güven puanına da girmezler.
    tasks = current.tasks("Deniz").json()
    assert all(set(a) == {"user", "ratedByMe"} for a in tasks["attendees"])
    assert me(client, people, "Deniz")["trust"] == {
        "score": None,
        "ratingCount": 0,
        "isNewMember": True,
        "oftenCancels": False,
    }

    current.clock.current = current.end + timedelta(hours=71, minutes=59)
    assert me(client, people, "Deniz")["trust"]["ratingCount"] == 0

    current.close_window()
    assert me(client, people, "Deniz")["trust"] == {
        "score": 5.0,
        "ratingCount": 3,
        "isNewMember": False,
        "oftenCancels": False,
    }


def test_us24_s3_people_who_did_not_take_part_cannot_rate(client, people, activity):
    current = activity()
    people.add("Deniz")
    current.user_ids["Deniz"] = me(client, people, "Deniz")["id"]
    current.finalize()

    assert_problem(current.rate("Deniz", "Ali"), 403, "NOT_AN_ATTENDEE")
    assert_problem(current.tasks("Deniz"), 403, "NOT_AN_ATTENDEE")
    body = assert_problem(current.rate("Ali", "Deniz"), 422, "VALIDATION_FAILED")
    assert body["errors"][0]["field"] == "rateeId"


def test_a_participant_who_left_cannot_rate(client, people, activity):
    current = activity()
    response = client.post(
        f"{API}/join-requests/{current.requests['Can']}/withdraw",
        headers=people.h("Can"),
    )
    assert response.status_code == 200, response.text
    current.finalize()

    assert_problem(current.rate("Can", "Ali"), 403, "NOT_AN_ATTENDEE")


def test_us24_s4_only_one_rating_per_person(activity):
    current = activity()
    current.finalize()
    assert current.rate("Ali", "Bora", 4).status_code == 201

    assert_problem(current.rate("Ali", "Bora", 2), 409, "ALREADY_RATED")


def test_cannot_rate_yourself(activity):
    current = activity()
    current.finalize()

    body = assert_problem(current.rate("Ali", "Ali"), 422, "VALIDATION_FAILED")
    assert body["errors"][0]["field"] == "rateeId"


def test_rating_closes_72_hours_after_the_end(activity):
    current = activity()
    current.clock.current = current.end + timedelta(hours=71, minutes=59)
    assert current.rate("Ali", "Bora").status_code == 201

    current.close_window()
    assert_problem(current.rate("Ali", "Can"), 409, "RATING_WINDOW_CLOSED")
    tasks = current.tasks("Ali").json()
    assert tasks["windowOpen"] is False
    assert {a["user"]["displayName"]: a["ratedByMe"] for a in tasks["attendees"]} == {
        "Ece": False,
        "Bora": True,
        "Can": False,
    }


def test_stars_are_between_1_and_5(activity):
    current = activity()
    current.finalize()

    for stars in (0, 6):
        body = assert_problem(current.rate("Ali", "Bora", stars), 422, "VALIDATION_FAILED")
        assert body["errors"][0]["field"] == "stars"

    lowest = current.rate("Ali", "Bora", 1)
    assert lowest.status_code == 201
    assert lowest.json()["stars"] == 1
    highest = current.rate("Ali", "Can", 5)
    assert highest.status_code == 201
    assert highest.json()["stars"] == 5
