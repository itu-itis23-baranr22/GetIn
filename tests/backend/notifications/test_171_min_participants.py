"""#171: en az katılımcı sayısı, başlangıca 3 saat kala otomatik iptal ve 24 saat uyarısı."""

import uuid

import pytest

from app.core import clock as app_clock
from app.models.listing import Listing
from app.services import min_participants, trust_service

from .conftest import (
    LISTINGS,
    act,
    assert_problem,
    joined,
    new_listing,
    notifications,
    starts_in,
    types,
)


def run(session_factory) -> int:
    with session_factory() as db:
        return min_participants.process_due(db, app_clock.now())


def stored(session_factory, listing_id) -> Listing:
    with session_factory() as db:
        return db.get(Listing, uuid.UUID(listing_id))


def detail(client, listing_id, headers=None) -> dict:
    response = client.get(f"{LISTINGS}/{listing_id}", headers=headers or {})
    assert response.status_code == 200, response.text
    return response.json()


def football(client, organizer, clock, hours=30, minimum=4, **overrides) -> dict:
    return new_listing(
        client,
        organizer,
        joinMode="open",
        capacity=6,
        minParticipants=minimum,
        startTime=starts_in(clock, hours=hours),
        **overrides,
    )


# ───────── yanıt ve doğrulama ─────────


def test_minimum_and_count_are_in_the_responses(client, people, clock):
    organizer = people.add("Ece")
    item = football(client, organizer, clock)
    joined(client, people.add("Ali"), item["id"])

    body = detail(client, item["id"])
    assert (body["minParticipants"], body["participantCount"], body["cancelReason"]) == (4, 2, None)
    summary = client.get(LISTINGS).json()["items"][0]
    assert (summary["minParticipants"], summary["participantCount"]) == (4, 2)


def test_without_a_minimum_nothing_changes(client, people, clock, session_factory):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, startTime=starts_in(clock, hours=4))
    clock.advance(hours=2)

    assert run(session_factory) == 0
    body = detail(client, item["id"])
    assert (body["minParticipants"], body["participantCount"], body["status"]) == (None, 1, "open")


@pytest.mark.parametrize(
    ("value", "code"),
    [(1, "greater_than_equal"), (101, "less_than_equal"), (7, "min_participants_above_capacity")],
)
def test_minimum_must_be_between_2_and_the_capacity(client, people, clock, value, code):
    response = client.post(
        LISTINGS,
        json=_body(clock, capacity=6, minParticipants=value),
        headers=people.add("Ece"),
    )

    body = assert_problem(response, 422, "VALIDATION_FAILED")
    assert [(e["field"], e["code"]) for e in body["errors"]] == [("minParticipants", code)]


def test_minimum_equal_to_the_capacity_is_allowed(client, people, clock):
    item = football(client, people.add("Ece"), clock, minimum=6)

    assert item["minParticipants"] == 6


def test_minimum_cannot_be_set_less_than_3_hours_before_the_start(client, people, clock):
    response = client.post(
        LISTINGS,
        json=_body(clock, hours=2, minutes=59, minParticipants=3),
        headers=people.add("Ece"),
    )

    body = assert_problem(response, 422, "VALIDATION_FAILED")
    assert body["errors"][0]["code"] == "min_participants_too_late"


def test_edit_limits(client, people, clock):
    organizer = people.add("Ece")
    item = football(client, organizer, clock, hours=30, minimum=4)

    def patch(**body):
        return client.patch(f"{LISTINGS}/{item['id']}", json=body, headers=people.h("Ece"))

    # Kimse katılmadan yükseltilebilir.
    assert patch(minParticipants=5).json()["minParticipants"] == 5
    joined(client, people.add("Ali"), item["id"])
    raised = patch(minParticipants=6)
    assert assert_problem(raised, 422, "VALIDATION_FAILED")["errors"][0]["code"] == (
        "min_participants_raised"
    )
    # Düşürülebilir ve kaldırılabilir; kaldırılan kural biri katıldıktan sonra geri konamaz.
    assert patch(minParticipants=3).json()["minParticipants"] == 3
    assert patch(minParticipants=None).json()["minParticipants"] is None
    assert patch(minParticipants=2).status_code == 422
    # Kapasite en az sayının altına inemez.
    item = football(client, people.h("Ece"), clock, hours=30, minimum=5, title="Basketbol maçı")
    response = client.patch(
        f"{LISTINGS}/{item['id']}", json={"capacity": 4}, headers=people.h("Ece")
    )
    errors = assert_problem(response, 422, "VALIDATION_FAILED")["errors"]
    assert [(e["field"], e["code"]) for e in errors] == [
        ("capacity", "min_participants_above_capacity")
    ]


def test_minimum_cannot_change_in_the_last_3_hours(client, people, clock):
    organizer = people.add("Ece")
    item = football(client, organizer, clock, hours=5)
    clock.advance(hours=2, minutes=1)

    response = client.patch(
        f"{LISTINGS}/{item['id']}", json={"minParticipants": 2}, headers=people.h("Ece")
    )

    assert assert_problem(response, 422, "VALIDATION_FAILED")["errors"][0]["code"] == (
        "min_participants_too_late"
    )
    # Başka bir alanın düzenlenmesi engellenmez.
    other = client.patch(
        f"{LISTINGS}/{item['id']}", json={"title": "Halı saha maçı"}, headers=people.h("Ece")
    )
    assert other.status_code == 200, other.text


# ───────── iptal (başlangıç − 3 saat) ─────────


def test_cancelled_at_exactly_3_hours_before_the_start(client, people, clock, session_factory):
    organizer = people.add("Ece")
    item = football(client, organizer, clock, hours=30, minimum=4)
    ali = people.add("Ali")
    joined(client, ali, item["id"])  # organizatörle 2 kişi
    clock.advance(hours=26, minutes=59, seconds=59)
    assert run(session_factory) == 0
    clock.advance(seconds=1)  # tam başlangıç − 3 saat

    assert run(session_factory) == 1
    assert run(session_factory) == 0  # bir kez

    body = detail(client, item["id"])
    assert (body["status"], body["cancelReason"]) == ("cancelled", "Not enough participants")
    assert types(client, people.h("Ali")) == ["listing_cancelled"]
    message = notifications(client, people.h("Ece"))["items"][0]
    assert message["type"] == "listing_cancelled"
    assert "2 of the 4 people needed" in message["body"]


def test_reached_minimum_counts_the_organizer(client, people, clock, session_factory):
    organizer = people.add("Ece")
    item = football(client, organizer, clock, hours=30, minimum=3)
    joined(client, people.add("Ali"), item["id"])
    joined(client, people.add("Veli"), item["id"])  # organizatörle 3 kişi
    clock.advance(hours=27)

    assert run(session_factory) == 0
    assert detail(client, item["id"])["status"] == "open"


def test_pending_requests_are_not_counted_but_notified(client, people, clock, session_factory):
    organizer = people.add("Ece")
    item = new_listing(
        client, organizer, capacity=4, minParticipants=3, startTime=starts_in(clock, hours=30)
    )
    ali, veli = people.add("Ali"), people.add("Veli")
    approved = joined(client, ali, item["id"])
    assert act(client, organizer, approved["id"], "approve").status_code == 200
    joined(client, veli, item["id"])  # onay bekliyor: sayılmaz
    clock.advance(hours=27)

    assert run(session_factory) == 1

    assert types(client, people.h("Veli"))[0] == "listing_cancelled"
    assert types(client, people.h("Ali"))[0] == "listing_cancelled"


def test_full_listing_with_a_waitlist_reaches_the_minimum(client, people, clock, session_factory):
    organizer = people.add("Ece")
    item = new_listing(
        client,
        organizer,
        capacity=2,
        joinMode="open",
        minParticipants=2,
        startTime=starts_in(clock, hours=30),
    )
    joined(client, people.add("Ali"), item["id"])
    joined(client, people.add("Veli"), item["id"])  # dolu: bekleme listesinde, sayılmaz
    clock.advance(hours=27)

    assert run(session_factory) == 0
    assert detail(client, item["id"])["participantCount"] == 2


def test_no_penalty_for_the_organizer(client, people, clock, session_factory):
    organizer = people.add("Ece")
    item = football(client, organizer, clock, hours=30, minimum=4)
    joined(client, people.add("Ali"), item["id"])
    clock.advance(hours=27)

    assert run(session_factory) == 1

    listing = stored(session_factory, item["id"])
    assert listing.cancelled_by_system is True
    assert listing.late_cancellation is False
    with session_factory() as db:
        penalties = trust_service._penalties(db, listing.organizer_id, app_clock.now())
    assert (penalties.late_cancellations, penalties.recent_events) == (0, 0)
    profile = client.get(f"{LISTINGS}/{item['id']}").json()["organizer"]
    assert profile["trust"]["oftenCancels"] is False


def test_organizer_cancellation_shows_no_reason(client, people, clock):
    organizer = people.add("Ece")
    item = football(client, organizer, clock)
    response = client.post(
        f"{LISTINGS}/{item['id']}/cancel", json={"reason": "Hava kötü"}, headers=organizer
    )
    assert response.status_code == 200, response.text

    assert detail(client, item["id"])["cancelReason"] is None


def test_started_or_already_cancelled_listings_are_left_alone(
    client, people, clock, session_factory
):
    organizer = people.add("Ece")
    item = football(client, organizer, clock, hours=4)
    other = football(client, organizer, clock, hours=4, title="İptal edilen maç")
    client.post(f"{LISTINGS}/{other['id']}/cancel", headers=organizer)
    clock.advance(hours=4, minutes=1)  # başladı (görev bu arada çalışmadı)

    assert run(session_factory) == 0
    assert detail(client, item["id"])["status"] == "started"


# ───────── uyarı (başlangıç − 24 saat) ─────────


def test_warning_24_hours_before_the_start_is_sent_once(client, people, clock, session_factory):
    organizer = people.add("Ece")
    item = football(client, organizer, clock, hours=30, minimum=4)
    joined(client, people.add("Ali"), item["id"])
    clock.advance(hours=5, minutes=59)
    run(session_factory)
    assert "participants_needed" not in types(client, people.h("Ece"))

    clock.advance(minutes=1)  # başlangıç − 24 saat
    run(session_factory)
    clock.advance(hours=1)
    run(session_factory)

    warnings = [
        n
        for n in notifications(client, people.h("Ece"))["items"]
        if n["type"] == "participants_needed"
    ]
    assert len(warnings) == 1
    assert "needs 2 more participants" in warnings[0]["body"]
    assert "participants_needed" not in types(client, people.h("Ali"))


def test_no_warning_when_the_minimum_is_reached(client, people, clock, session_factory):
    organizer = people.add("Ece")
    item = football(client, organizer, clock, hours=30, minimum=2)
    joined(client, people.add("Ali"), item["id"])
    clock.advance(hours=6)

    run(session_factory)

    assert "participants_needed" not in types(client, people.h("Ece"))


def test_no_warning_for_a_listing_created_less_than_24_hours_before(
    client, people, clock, session_factory
):
    organizer = people.add("Ece")
    football(client, organizer, clock, hours=20, minimum=4)

    run(session_factory)
    clock.advance(hours=10)
    run(session_factory)

    assert "participants_needed" not in types(client, people.h("Ece"))


def test_the_job_runs_the_step(client, people, clock, session_factory, monkeypatch):
    from app.services import jobs

    organizer = people.add("Ece")
    item = football(client, organizer, clock, hours=4, minimum=4)
    clock.advance(hours=1)
    monkeypatch.setattr(jobs, "SessionLocal", session_factory)

    jobs.run_once(push_sender=_NoPush())

    assert detail(client, item["id"])["status"] == "cancelled"


class _NoPush:
    def send(self, message) -> None:  # noqa: ARG002
        return None


def _body(clock, hours=30, minutes=0, **overrides) -> dict:
    from ..listings.conftest import listing_body

    return listing_body(startTime=starts_in(clock, hours=hours, minutes=minutes), **overrides)
