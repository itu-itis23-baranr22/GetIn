"""US-21 (FR-26) kabul testleri: aktiviteden ayrılma
(tests/features/t09_participation_notifications.feature).

US-21-S2'deki uyarı ve onay istemcide yapılır (NFR-09); sunucu `lastMinuteCancellation` döner.
"""

import uuid

from sqlalchemy import text

from .conftest import (
    API,
    LISTINGS,
    act,
    assert_problem,
    joined,
    listing,
    new_listing,
    requests_of,
    starts_in,
    statuses,
)


def leave(client, headers, request_id):
    return act(client, headers, request_id, "withdraw")


def test_us21_s1_leave_an_activity(client, people, clock):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, capacity=2, joinMode="open")
    ali = people.add("Ali")
    request = joined(client, ali, item["id"])
    joined(client, people.add("Veli"), item["id"])

    response = leave(client, ali, request["id"])

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["joinRequest"]["status"] == "withdrawn"
    assert body["lastMinuteCancellation"] is False
    assert statuses(requests_of(client, organizer, item["id"])) == [
        ("Ali", "withdrawn"),
        ("Veli", "offered"),
    ]
    # US-12-S5: ayrılan kullanıcı tam noktayı artık göremez.
    assert listing(client, item["id"], ali)["exactLocation"] is None


def test_us21_leaving_two_days_before_is_not_recorded(client, people, clock):
    item = new_listing(
        client, people.add("Ece"), joinMode="open", startTime=starts_in(clock, days=2)
    )
    ali = people.add("Ali")
    request = joined(client, ali, item["id"])

    assert leave(client, ali, request["id"]).json()["lastMinuteCancellation"] is False


def test_us21_s4_penalty_for_a_normal_late_cancellation(client, people, clock):
    item = new_listing(
        client, people.add("Ece"), joinMode="open", startTime=starts_in(clock, days=5, hours=3)
    )
    request = joined(client, people.add("Ali"), item["id"])  # 5 gün önce onaylandı

    clock.advance(days=5)  # başlangıca 3 saat kala

    assert leave(client, people.h("Ali"), request["id"]).json()["lastMinuteCancellation"] is True


def test_us21_s3_no_penalty_after_a_last_minute_promotion(client, people, clock):
    item = new_listing(
        client, people.add("Ece"), capacity=2, joinMode="open", startTime=starts_in(clock, hours=20)
    )
    first = joined(client, people.add("Ali"), item["id"])
    veli = people.add("Veli")
    waiting = joined(client, veli, item["id"])
    leave(client, people.h("Ali"), first["id"])
    act(client, veli, waiting["id"], "offer/accept")  # başlangıca 20 saat kala yükseldi

    clock.advance(hours=10)

    assert leave(client, people.h("Veli"), waiting["id"]).json()["lastMinuteCancellation"] is False


def test_us21_s5_no_penalty_after_a_change_of_plan(client, people, clock):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, joinMode="open", startTime=starts_in(clock, days=5))
    request = joined(client, people.add("Ali"), item["id"])
    clock.advance(days=4)
    client.patch(
        f"{LISTINGS}/{item['id']}",
        json={"startTime": starts_in(clock, hours=10)},
        headers=people.h("Ece"),
    )

    response = leave(client, people.h("Ali"), request["id"])

    assert response.json()["lastMinuteCancellation"] is False


def test_us21_approved_after_the_change_of_plan_is_penalised(client, people, clock):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, joinMode="open", startTime=starts_in(clock, days=5))
    client.patch(
        f"{LISTINGS}/{item['id']}",
        json={"startTime": starts_in(clock, hours=10)},
        headers=organizer,
    )
    request = joined(client, people.add("Ali"), item["id"])

    assert leave(client, people.h("Ali"), request["id"]).json()["lastMinuteCancellation"] is True


def test_withdraw_a_pending_or_waitlisted_request_is_never_a_penalty(client, people, clock):
    item = new_listing(client, people.add("Ece"), startTime=starts_in(clock, hours=3))
    ali = people.add("Ali")
    request = joined(client, ali, item["id"])

    body = leave(client, ali, request["id"]).json()

    assert body["joinRequest"]["status"] == "withdrawn"
    assert body["lastMinuteCancellation"] is False


def test_cannot_leave_after_the_start(client, people, clock):
    item = new_listing(
        client, people.add("Ece"), joinMode="open", startTime=starts_in(clock, hours=1)
    )
    ali = people.add("Ali")
    request = joined(client, ali, item["id"])
    clock.advance(hours=1)

    assert_problem(leave(client, ali, request["id"]), 409, "INVALID_REQUEST_STATE")


def test_only_the_applicant_can_withdraw(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer)
    request = joined(client, people.add("Ali"), item["id"])

    assert_problem(leave(client, organizer, request["id"]), 403, "FORBIDDEN")


def test_my_join_requests(client, people, clock):
    organizer = people.add("Ece")
    later = new_listing(client, organizer, title="Sonraki", startTime=starts_in(clock, days=6))
    sooner = new_listing(client, organizer, title="Önceki", startTime=starts_in(clock, days=2))
    ali = people.add("Ali")
    joined(client, ali, later["id"])
    joined(client, ali, sooner["id"])

    mine = client.get(f"{API}/users/me/join-requests", headers=ali).json()

    assert [r["listing"]["title"] for r in mine["items"]] == ["Önceki", "Sonraki"]
    assert mine["totalItems"] == 2
    filtered = client.get(
        f"{API}/users/me/join-requests", params={"status": "approved"}, headers=ali
    ).json()
    assert filtered["items"] == []


def test_rejoining_keeps_the_last_minute_cancellation_record(
    client, people, clock, session_factory
):
    """FR-26, FR-37: geç ayrılıp yeniden istek gönderen kullanıcının kaydı silinmez."""
    item = new_listing(
        client, people.add("Ece"), joinMode="open", startTime=starts_in(clock, hours=10)
    )
    ali = people.add("Ali")
    request = joined(client, ali, item["id"])
    assert leave(client, ali, request["id"]).json()["lastMinuteCancellation"] is True

    again = joined(client, ali, item["id"])
    assert again["id"] == request["id"]

    with session_factory() as db:
        flag = db.execute(
            text("SELECT last_minute_cancellation FROM join_requests WHERE id = :id"),
            {"id": uuid.UUID(request["id"]).hex},
        ).scalar_one()
    assert flag in (True, 1)


def test_leaving_a_cancelled_activity_is_refused(client, people, clock):
    """Organizatörün iptali katılımcıya son dakika iptali olarak yazılmaz."""
    organizer = people.add("Ece")
    item = new_listing(client, organizer, joinMode="open", startTime=starts_in(clock, hours=10))
    ali = people.add("Ali")
    request = joined(client, ali, item["id"])
    client.post(f"{LISTINGS}/{item['id']}/cancel", headers=organizer)

    assert_problem(leave(client, ali, request["id"]), 409, "LISTING_NOT_JOINABLE")
