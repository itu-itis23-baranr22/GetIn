"""US-18 (FR-22, FR-24) kabul testleri: katılım isteği
(tests/features/t09_participation_notifications.feature).

Organizatöre bildirim (US-18-S1) ve süresi dolan isteğin bildirimi (US-18-S7) bildirim
servisiyle (#42) test edilecek. Eşzamanlı istekler (US-18-S4, S5) PostgreSQL'de satır
kilidiyle sıraya girer; burada sıralı istekler test edilir.
"""

import pytest

from .conftest import (
    API,
    assert_problem,
    join,
    joined,
    listing,
    new_listing,
    requests_of,
    starts_in,
    statuses,
)


def test_us18_s1_send_a_join_request(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer)
    ali = people.add("Ali")

    request = joined(client, ali, item["id"], "first longer hike for me")

    assert request["status"] == "pending"
    assert request["message"] == "first longer hike for me"
    assert request["listing"]["id"] == item["id"]
    assert request["applicant"]["displayName"] == "Ali"
    assert request["waitlistPosition"] is None
    assert request["offer"] is None
    # Organizatör isteği ve mesajı görür.
    seen = requests_of(client, organizer, item["id"])
    assert seen[0]["message"] == "first longer hike for me"


def test_us18_s1_message_is_optional(client, people):
    item = new_listing(client, people.add("Ece"))

    assert joined(client, people.add("Ali"), item["id"])["message"] is None


@pytest.mark.parametrize("join_mode", ["approval_required", "open"])
def test_us18_s2_duplicate_request(client, people, join_mode):
    item = new_listing(client, people.add("Ece"), joinMode=join_mode)
    ali = people.add("Ali")
    first = joined(client, ali, item["id"])

    body = assert_problem(join(client, ali, item["id"]), 409, "ALREADY_REQUESTED")
    assert first["status"] in body["detail"]


def test_us18_s2_duplicate_while_waitlisted(client, people):
    item = new_listing(client, people.add("Ece"), capacity=2, joinMode="open")
    joined(client, people.add("Ali"), item["id"])
    veli = people.add("Veli")
    assert joined(client, veli, item["id"])["status"] == "waitlisted"

    assert_problem(join(client, veli, item["id"]), 409, "ALREADY_REQUESTED")


def test_us18_s3_own_activity(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer)

    assert_problem(join(client, organizer, item["id"]), 409, "OWN_LISTING")


def test_us18_s3_started_activity(client, people, clock):
    item = new_listing(client, people.add("Ece"), startTime=starts_in(clock, hours=1))
    ali = people.add("Ali")
    clock.advance(hours=1)

    assert_problem(join(client, ali, item["id"]), 409, "LISTING_NOT_JOINABLE")


def test_us18_s4_two_requests_for_the_last_place(client, people):
    item = new_listing(client, people.add("Ece"), capacity=2, joinMode="open")

    first = joined(client, people.add("Ali"), item["id"])
    second = joined(client, people.add("Veli"), item["id"])

    assert first["status"] == "approved"
    assert second["status"] == "waitlisted"
    assert second["waitlistPosition"] == 1
    assert listing(client, item["id"])["placesLeft"] == 0


def test_us18_s5_many_requests_for_the_last_places(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, capacity=3, joinMode="open")
    names = [f"User{n:02d}" for n in range(20)]

    results = [joined(client, people.add(name), item["id"]) for name in names]

    assert [r["status"] for r in results] == ["approved"] * 2 + ["waitlisted"] * 18
    assert [r["waitlistPosition"] for r in results[2:]] == list(range(1, 19))
    waitlisted = requests_of(client, organizer, item["id"], status="waitlisted")
    assert [r["applicant"]["displayName"] for r in waitlisted] == names[2:]


def test_us18_s6_no_new_request_after_a_rejection(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer)
    ali = people.add("Ali")
    request = joined(client, ali, item["id"])
    client.post(f"{API}/join-requests/{request['id']}/reject", headers=organizer)

    assert_problem(join(client, ali, item["id"]), 409, "PREVIOUSLY_REJECTED")


def test_us18_s7_pending_requests_expire_at_the_start(client, people, clock):
    item = new_listing(client, people.add("Ece"), startTime=starts_in(clock, hours=5))
    ali = people.add("Ali")
    joined(client, ali, item["id"])

    clock.advance(hours=5)

    mine = client.get(
        f"{API}/users/me/join-requests", params={"upcomingOnly": "false"}, headers=people.h("Ali")
    ).json()
    assert mine["items"][0]["status"] == "expired"
    assert statuses(requests_of(client, people.h("Ece"), item["id"])) == [("Ali", "expired")]


def test_withdrawn_request_can_be_sent_again_and_goes_to_the_end(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, capacity=2, joinMode="open")
    joined(client, people.add("Ali"), item["id"])
    veli = people.add("Veli")
    zeynep = people.add("Zeynep")
    veli_request = joined(client, veli, item["id"])
    joined(client, zeynep, item["id"])

    client.post(f"{API}/join-requests/{veli_request['id']}/withdraw", headers=veli)
    again = joined(client, veli, item["id"])

    assert again["id"] == veli_request["id"]
    assert again["status"] == "waitlisted"
    assert again["waitlistPosition"] == 2  # Zeynep'in arkasında


def test_cancelled_listing_is_not_joinable(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer)
    client.post(f"{API}/listings/{item['id']}/cancel", headers=organizer)

    assert_problem(join(client, people.add("Ali"), item["id"]), 409, "LISTING_NOT_JOINABLE")


def test_listing_under_review_is_not_found(client, people):
    item = new_listing(client, people.add("Ece"), description="Salak olan gelmesin.")

    assert_problem(join(client, people.add("Ali"), item["id"]), 404, "NOT_FOUND")


def test_unknown_listing(client, people):
    response = join(client, people.add("Ali"), "00000000-0000-4000-8000-000000000000")

    assert_problem(response, 404, "NOT_FOUND")


def test_message_is_limited(client, people):
    item = new_listing(client, people.add("Ece"))
    ali = people.add("Ali")

    response = join(client, ali, item["id"], "x" * 301)

    assert_problem(response, 422, "VALIDATION_FAILED")

    ok = join(client, ali, item["id"], "x" * 300)
    assert ok.status_code == 201
    assert ok.json()["message"] == "x" * 300


def test_sign_in_required(client, people):
    item = new_listing(client, people.add("Ece"))

    assert_problem(join(client, {}, item["id"]), 401, "UNAUTHENTICATED")
