"""US-25 güven puanı ve US-42 "Often cancels" rozeti (FR-35.2, FR-36, FR-37, FR-54)."""

from datetime import timedelta

import pytest

from app.services.trust_service import score_from

from .conftest import (
    API,
    LISTINGS,
    act,
    joined,
    me,
    new_listing,
    profile,
    rated_activity,
    starts_in,
)

NEW_MEMBER = {"score": None, "ratingCount": 0, "isNewMember": True, "oftenCancels": False}


def _leave_at_the_last_minute(client, people, clock, name: str, organizer: str = "Org") -> None:
    """`name` başlangıca 10 saat kala katıldığı etkinlikten ayrılır (FR-26)."""
    if organizer not in people.emails:
        people.add(organizer)
    listing = new_listing(
        client, people.h(organizer), joinMode="open", startTime=starts_in(clock, hours=10)
    )
    request = joined(client, people.h(name), listing["id"])
    response = act(client, people.h(name), request["id"], "withdraw")
    assert response.status_code == 200, response.text
    assert response.json()["lastMinuteCancellation"] is True


def test_us25_s1_score_from_ratings_on_the_profile(client, people, activity):
    rated_activity(activity, "Deniz", [5, 4, 4])

    trust = profile(client, people, "P0Deniz", "Deniz")["trust"]

    assert trust == {"score": 4.3, "ratingCount": 3, "isNewMember": False, "oftenCancels": False}


def test_us25_s3_fewer_than_3_ratings_is_a_new_member(client, people, activity):
    rated_activity(activity, "Deniz", [5, 5])

    trust = profile(client, people, "P0Deniz", "Deniz")["trust"]

    assert trust == {"score": None, "ratingCount": 2, "isNewMember": True, "oftenCancels": False}


def test_us25_s2_no_show_and_last_minute_leave_are_penalised(client, people, activity, clock):
    rated_activity(activity, "Deniz", [5, 5, 5])
    assert me(client, people, "Deniz")["trust"]["score"] == 5.0

    _leave_at_the_last_minute(client, people, clock, "Deniz")
    assert me(client, people, "Deniz")["trust"]["score"] == 4.8  # 5 - 0.25, bir ondalık

    current = activity(organizer="Org2", participants=("Deniz", "Ali"))
    current.finish()
    assert current.mark({"Deniz": "no_show"}).status_code == 200
    assert me(client, people, "Deniz")["trust"]["score"] == 4.2  # 5 - 0.25 - 0.5, yuvarlanır


def test_us25_s4_organizer_cancels_at_the_last_minute(client, people, activity, clock):
    rated_activity(activity, "Deniz", [5, 5, 5])
    listing = new_listing(
        client, people.h("Deniz"), joinMode="open", startTime=starts_in(clock, hours=10)
    )
    people.add("Ali")
    joined(client, people.h("Ali"), listing["id"])

    response = client.post(f"{LISTINGS}/{listing['id']}/cancel", headers=people.h("Deniz"))

    assert response.status_code == 200, response.text
    assert response.json()["lateCancellation"] is True
    assert me(client, people, "Deniz")["trust"]["score"] == 4.8  # 5 - 0.25, yuvarlanır


def test_us25_s5_organizer_cancels_early(client, people, activity, clock):
    rated_activity(activity, "Deniz", [5, 5, 5])
    listing = new_listing(
        client, people.h("Deniz"), joinMode="open", startTime=starts_in(clock, days=4)
    )
    people.add("Ali")
    joined(client, people.h("Ali"), listing["id"])

    response = client.post(f"{LISTINGS}/{listing['id']}/cancel", headers=people.h("Deniz"))

    assert response.json()["lateCancellation"] is False
    assert me(client, people, "Deniz")["trust"]["score"] == 5.0


def test_late_cancellation_without_participants_is_not_penalised(client, people, clock):
    people.add("Deniz")
    listing = new_listing(client, people.h("Deniz"), startTime=starts_in(clock, hours=10))

    response = client.post(f"{LISTINGS}/{listing['id']}/cancel", headers=people.h("Deniz"))

    assert response.json()["lateCancellation"] is False


@pytest.mark.parametrize(
    ("ratings", "penalty", "score"),
    [
        ([1, 1, 1], 2.0, 0.0),  # asla 0'ın altında değil
        ([5, 5, 5], 0.0, 5.0),  # asla 5'in üstünde değil
        ([5, 4, 4], 0.25, 4.1),
        ([5, 5], 0.0, None),  # 3 puandan az: "New member"
    ],
)
def test_us25_s6_score_limits(ratings, penalty, score):
    assert score_from(ratings, penalty) == score


def test_us25_s6_each_event_is_penalised_once(client, people, activity):
    rated_activity(activity, "Deniz", [1, 1, 1])
    current = activity(organizer="Org2", participants=("Deniz", "Ali"))
    current.finish()
    current.mark({"Deniz": "no_show"})
    current.mark({"Deniz": "no_show"})  # aynı işaretleme yeniden kaydedilir

    first = me(client, people, "Deniz")["trust"]
    second = me(client, people, "Deniz")["trust"]

    assert first == second
    assert first["score"] == 0.5  # 1 - 0.5; iki kez sayılsaydı 0


def test_us42_s1_badge_after_3_late_events_in_90_days(client, people, clock):
    people.add("Deniz")
    for organizer in ("O1", "O2"):
        _leave_at_the_last_minute(client, people, clock, "Deniz", organizer)
    assert profile(client, people, "O1", "Deniz")["trust"]["oftenCancels"] is False

    _leave_at_the_last_minute(client, people, clock, "Deniz", "O3")

    assert profile(client, people, "O1", "Deniz")["trust"]["oftenCancels"] is True
    # Katılım isteğinde de görünür.
    listing = new_listing(client, people.h("O1"), startTime=starts_in(clock, days=3))
    request = joined(client, people.h("Deniz"), listing["id"])
    assert request["applicant"]["trust"]["oftenCancels"] is True
    requests = client.get(
        f"{LISTINGS}/{listing['id']}/join-requests", headers=people.h("O1")
    ).json()["items"]
    assert requests[0]["applicant"]["trust"]["oftenCancels"] is True


def test_us42_s2_badge_on_an_organizer_who_cancels(client, people, clock):
    people.add("Deniz")
    people.add("Ali")
    for _ in range(3):
        listing = new_listing(
            client, people.h("Deniz"), joinMode="open", startTime=starts_in(clock, hours=10)
        )
        joined(client, people.h("Ali"), listing["id"])
        client.post(f"{LISTINGS}/{listing['id']}/cancel", headers=people.h("Deniz"))

    listing = new_listing(client, people.h("Deniz"), startTime=starts_in(clock, days=3))
    detail = client.get(f"{LISTINGS}/{listing['id']}", headers=people.h("Ali")).json()
    assert detail["organizer"]["trust"]["oftenCancels"] is True
    found = client.get(LISTINGS, headers=people.h("Ali")).json()["items"]
    assert [item["organizer"]["trust"]["oftenCancels"] for item in found] == [True]


def test_us42_s3_badge_disappears_after_90_days(client, people, clock):
    people.add("Deniz")
    for organizer in ("O1", "O2", "O3"):
        _leave_at_the_last_minute(client, people, clock, "Deniz", organizer)
    assert me(client, people, "Deniz")["trust"]["oftenCancels"] is True

    clock.advance(days=90)

    assert me(client, people, "Deniz")["trust"]["oftenCancels"] is False


def test_us42_s4_new_member_has_no_badge(client, people):
    people.add("Deniz")
    people.add("Ali")

    assert profile(client, people, "Ali", "Deniz")["trust"] == NEW_MEMBER


def test_trust_counts_no_shows_for_the_badge(client, people, activity):
    for index in range(3):
        current = activity(organizer=f"Org{index}", participants=("Deniz", f"X{index}"))
        current.finish()
        current.mark({"Deniz": "no_show"})

    trust = me(client, people, "Deniz")["trust"]
    assert trust["oftenCancels"] is True
    assert trust["isNewMember"] is True  # puanı yok, ama rozet görünür (FR-54.1)


def test_current_user_sees_their_own_trust(client, people):
    people.add("Deniz")

    assert me(client, people, "Deniz")["trust"] == NEW_MEMBER
    assert client.get(f"{API}/users/me", headers=people.h("Deniz")).status_code == 200


def test_score_is_rounded_to_one_decimal(client, people, activity):
    rated_activity(activity, "Deniz", [5, 4, 4, 4])

    assert me(client, people, "Deniz")["trust"]["score"] == 4.2


def test_ratings_count_only_after_their_window_closes(client, people, activity):
    first = rated_activity(activity, "Deniz", [5, 5, 5])
    second = activity(organizer="Org2", participants=("Deniz", "Ali"))
    second.finalize()
    second.rate("Ali", "Deniz", 1)

    assert me(client, people, "Deniz")["trust"]["ratingCount"] == 3
    second.close_window()
    assert me(client, people, "Deniz")["trust"]["ratingCount"] == 4
    assert first.end < second.end - timedelta(days=1)


def test_automatic_moderation_removal_penalises_trust_score(client, people, activity, clock):
    rated_activity(activity, "Deniz", [5, 5, 5])
    assert me(client, people, "Deniz")["trust"]["score"] == 5.0

    people.add("Org2")
    listing = new_listing(
        client, people.h("Org2"), joinMode="open", startTime=starts_in(clock, days=3)
    )
    joined(client, people.h("Deniz"), listing["id"])
    board = f"{LISTINGS}/{listing['id']}/messages"
    for n in range(3):
        posted = client.post(
            board, json={"body": f"Salak gibi davranmayın #{n + 1}"}, headers=people.h("Deniz")
        )
        assert posted.status_code == 201, posted.text
        clock.advance(seconds=1)

    kicked = client.post(
        board, json={"body": "Salak gibi davranmayın #4"}, headers=people.h("Deniz")
    )
    assert kicked.status_code == 403
    assert kicked.json()["code"] == "REMOVED_FOR_FLAGGED_MESSAGES"

    trust = me(client, people, "Deniz")["trust"]
    assert trust["score"] == 4.5
    assert trust["oftenCancels"] is False


def test_manual_organizer_removal_does_not_penalise_trust_score(client, people, activity, clock):
    rated_activity(activity, "Deniz", [5, 5, 5])
    people.add("Org2")
    listing = new_listing(
        client, people.h("Org2"), joinMode="open", startTime=starts_in(clock, days=3)
    )
    request = joined(client, people.h("Deniz"), listing["id"])

    removed = act(client, people.h("Org2"), request["id"], "remove")
    assert removed.status_code == 200, removed.text
    assert me(client, people, "Deniz")["trust"]["score"] == 5.0
