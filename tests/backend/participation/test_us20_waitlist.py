"""US-20 (FR-24, FR-25) kabul testleri: onaylı teklifle bekleme listesi
(tests/features/t09_participation_notifications.feature)."""

from app.core import clock as app_clock
from app.services.participation_service import refresh_due_listings

from .conftest import (
    API,
    act,
    assert_problem,
    join,
    joined,
    listing,
    new_listing,
    requests_of,
    starts_in,
    statuses,
)

MY_REQUESTS = f"{API}/users/me/join-requests"


def full_listing(client, people, clock, capacity=2, **overrides):
    """Kapasitesi dolu açık ilan: Ece organizatör, A..(capacity-1) onaylı."""
    organizer = people.add("Ece")
    item = new_listing(client, organizer, capacity=capacity, joinMode="open", **overrides)
    approved = [joined(client, people.add(f"P{n}"), item["id"]) for n in range(capacity - 1)]
    return organizer, item, approved


def test_us20_s1_join_a_full_activity(client, people, clock):
    _, item, _ = full_listing(client, people, clock)

    request = joined(client, people.add("Ali"), item["id"])

    assert request["status"] == "waitlisted"
    assert request["waitlistPosition"] == 1
    assert listing(client, item["id"])["waitlistOnly"] is True


def test_us20_s2_offer_and_confirmation(client, people, clock):
    _, item, approved = full_listing(client, people, clock, startTime=starts_in(clock, days=3))
    ali = people.add("Ali")
    waiting = joined(client, ali, item["id"])

    act(client, people.h("P0"), approved[0]["id"], "withdraw")

    offer = client.get(MY_REQUESTS, headers=ali).json()["items"][0]
    assert offer["status"] == "offered"
    assert offer["offer"] == {
        "offeredAt": "2026-11-20T12:00:00+03:00",
        "expiresAt": "2026-11-20T14:00:00+03:00",  # 2 saat
    }
    # "I'm joining" seçilene kadar katılımcı değildir.
    assert listing(client, item["id"], ali)["exactLocation"] is None

    accepted = act(client, ali, waiting["id"], "offer/accept")

    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["status"] == "approved"
    assert accepted.json()["promotedFromWaitlist"] is True
    assert listing(client, item["id"], ali)["exactLocation"] is not None


def test_us20_s3_no_answer(client, people, clock):
    organizer, item, approved = full_listing(
        client, people, clock, startTime=starts_in(clock, days=3)
    )
    ali = people.add("Ali")
    ali_request = joined(client, ali, item["id"])
    joined(client, people.add("Veli"), item["id"])
    act(client, people.h("P0"), approved[0]["id"], "withdraw")

    clock.advance(hours=2)

    assert statuses(requests_of(client, organizer, item["id"], status=["offered", "expired"])) == [
        ("Ali", "expired"),
        ("Veli", "offered"),
    ]
    assert_problem(act(client, ali, ali_request["id"], "offer/accept"), 409, "OFFER_EXPIRED")


def test_us20_s3_periodic_refresh_passes_the_offer_on(client, people, clock, session_factory):
    """Kimse ilana dokunmasa da periyodik görev teklifi sıradakine geçirir (#42'de bağlanacak)."""
    organizer, item, approved = full_listing(
        client, people, clock, startTime=starts_in(clock, days=3)
    )
    joined(client, people.add("Ali"), item["id"])
    joined(client, people.add("Veli"), item["id"])
    act(client, people.h("P0"), approved[0]["id"], "withdraw")
    clock.advance(hours=2)

    with session_factory() as db:
        assert refresh_due_listings(db, app_clock.now()) == 1

    mine = client.get(MY_REQUESTS, headers=people.h("Veli")).json()
    assert mine["items"][0]["status"] == "offered"


def test_us20_s4_decline_the_offer(client, people, clock):
    organizer, item, approved = full_listing(
        client, people, clock, startTime=starts_in(clock, days=3)
    )
    ali = people.add("Ali")
    ali_request = joined(client, ali, item["id"])
    joined(client, people.add("Veli"), item["id"])
    act(client, people.h("P0"), approved[0]["id"], "withdraw")

    response = act(client, ali, ali_request["id"], "offer/decline")

    assert response.json()["status"] == "withdrawn"
    assert statuses(requests_of(client, organizer, item["id"], status="offered")) == [
        ("Veli", "offered")
    ]


def test_us20_s5_short_deadline_close_to_the_start(client, people, clock):
    _, item, approved = full_listing(client, people, clock, startTime=starts_in(clock, hours=2))
    ali = people.add("Ali")
    joined(client, ali, item["id"])

    act(client, people.h("P0"), approved[0]["id"], "withdraw")

    offer = client.get(MY_REQUESTS, headers=ali).json()["items"][0]["offer"]
    assert offer["expiresAt"] == "2026-11-20T12:30:00+03:00"  # 30 dakika


def test_us20_s6_waitlist_order(client, people, clock):
    organizer, item, approved = full_listing(
        client, people, clock, capacity=3, startTime=starts_in(clock, days=3)
    )
    for name in ("Ali", "Veli", "Zeynep"):
        joined(client, people.add(name), item["id"])

    for request in approved:
        act(client, people.h(request["applicant"]["displayName"]), request["id"], "withdraw")

    assert statuses(
        requests_of(client, organizer, item["id"], status=["offered", "waitlisted"])
    ) == [
        ("Ali", "offered"),
        ("Veli", "offered"),
        ("Zeynep", "waitlisted"),
    ]


def test_us20_s7_the_offered_place_is_reserved(client, people, clock):
    _, item, approved = full_listing(client, people, clock, startTime=starts_in(clock, days=3))
    joined(client, people.add("Ali"), item["id"])
    act(client, people.h("P0"), approved[0]["id"], "withdraw")

    newcomer = joined(client, people.add("Veli"), item["id"])

    assert newcomer["status"] == "waitlisted"
    assert listing(client, item["id"])["placesLeft"] == 0


def test_us20_s8_offer_never_ends_after_the_start(client, people, clock):
    _, item, approved = full_listing(client, people, clock, startTime=starts_in(clock, minutes=20))
    ali = people.add("Ali")
    joined(client, ali, item["id"])

    act(client, people.h("P0"), approved[0]["id"], "withdraw")

    offer = client.get(MY_REQUESTS, headers=ali).json()["items"][0]["offer"]
    assert offer["expiresAt"] == "2026-11-20T12:20:00+03:00"  # başlangıç saati


def test_us20_s9_confirmation_and_a_new_request(client, people, clock):
    _, item, approved = full_listing(client, people, clock, startTime=starts_in(clock, days=3))
    ali = people.add("Ali")
    ali_request = joined(client, ali, item["id"])
    act(client, people.h("P0"), approved[0]["id"], "withdraw")

    newcomer = join(client, people.add("Veli"), item["id"])
    accepted = act(client, ali, ali_request["id"], "offer/accept")

    assert newcomer.json()["status"] == "waitlisted"
    assert accepted.json()["status"] == "approved"
    details = listing(client, item["id"])
    assert details["placesLeft"] == 0 and details["capacity"] == 2


def test_capacity_increase_offers_places_to_the_waitlist(client, people, clock):
    organizer, item, _ = full_listing(client, people, clock)
    joined(client, people.add("Ali"), item["id"])

    client.patch(f"{API}/listings/{item['id']}", json={"capacity": 3}, headers=organizer)

    assert statuses(requests_of(client, organizer, item["id"], status="offered")) == [
        ("Ali", "offered")
    ]


def test_accept_without_an_offer(client, people, clock):
    _, item, _ = full_listing(client, people, clock)
    ali = people.add("Ali")
    request = joined(client, ali, item["id"])

    assert_problem(act(client, ali, request["id"], "offer/accept"), 409, "INVALID_REQUEST_STATE")
    assert_problem(act(client, ali, request["id"], "offer/decline"), 409, "INVALID_REQUEST_STATE")


def test_only_the_applicant_can_answer_an_offer(client, people, clock):
    organizer, item, approved = full_listing(client, people, clock)
    request = joined(client, people.add("Ali"), item["id"])
    act(client, people.h("P0"), approved[0]["id"], "withdraw")

    assert_problem(act(client, organizer, request["id"], "offer/accept"), 403, "FORBIDDEN")
