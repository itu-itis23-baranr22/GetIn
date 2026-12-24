"""US-36 (katılım modu), US-43 (istek sınırları), US-08 (kısıtlı ilanlar) ve #28'den kalan
ilan kuralları (US-10-S2, US-12-S2, iptal bildirimi sayısı)."""

import uuid

import pytest

from app.models.university import University

from .conftest import (
    LISTINGS,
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

# ───────── US-36: katılım modu ─────────


def test_us36_s2_open_listing_approves_immediately(client, people):
    item = new_listing(client, people.add("Ece"), joinMode="open")

    assert joined(client, people.add("Ali"), item["id"])["status"] == "approved"


def test_us36_s3_open_listing_when_full(client, people):
    item = new_listing(client, people.add("Ece"), joinMode="open", capacity=2)
    joined(client, people.add("Ali"), item["id"])

    assert joined(client, people.add("Veli"), item["id"])["status"] == "waitlisted"


def test_us36_s4_approval_required_listing(client, people):
    item = new_listing(client, people.add("Ece"))

    assert joined(client, people.add("Ali"), item["id"])["status"] == "pending"


def test_us36_s5_switch_to_open(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, capacity=3)
    for name in ("A", "B", "C"):
        joined(client, people.add(name), item["id"])

    response = client.patch(
        f"{LISTINGS}/{item['id']}", json={"joinMode": "open"}, headers=organizer
    )

    assert response.status_code == 200, response.text
    assert statuses(requests_of(client, organizer, item["id"])) == [
        ("A", "approved"),
        ("B", "approved"),
        ("C", "waitlisted"),
    ]


# ───────── US-43: istek sınırları ─────────


def listings_by_many_organizers(client, people, count, **overrides) -> list[dict]:
    """Organizatör başına günde 5 ilan sınırı (FR-55) yüzünden birden çok organizatör."""
    items = []
    for n in range(count):
        if n % 5 == 0:
            organizer = people.add(f"Org{n // 5}")
        items.append(new_listing(client, organizer, title=f"İlan {n + 1}", **overrides))
    return items


def test_us43_s1_too_many_pending_requests(client, people):
    items = listings_by_many_organizers(client, people, 11)
    ali = people.add("Ali")
    for item in items[:10]:
        joined(client, ali, item["id"])

    body = assert_problem(join(client, ali, items[10]["id"]), 429, "RATE_LIMITED")
    assert "Wait for answers" in body["detail"]


def test_us43_s3_waitlisted_requests_are_not_counted(client, people):
    items = listings_by_many_organizers(client, people, 11, capacity=2, joinMode="open")
    for n, item in enumerate(items[:10]):
        joined(client, people.add(f"First{n}"), item["id"])  # her ilan dolar
    ali = people.add("Ali")
    for item in items[:10]:
        assert joined(client, ali, item["id"])["status"] == "waitlisted"

    assert join(client, ali, items[10]["id"]).status_code == 201


def test_us43_s4_daily_request_limit(client, people, clock):
    items = listings_by_many_organizers(client, people, 31, joinMode="open")
    ali = people.add("Ali")
    for item in items[:30]:
        joined(client, ali, item["id"])

    body = assert_problem(join(client, ali, items[30]["id"]), 429, "RATE_LIMITED")
    assert "tomorrow" in body["detail"]
    clock.advance(hours=12)  # İstanbul'da yeni gün (09:00 UTC + 12 saat = 00:00)
    assert join(client, people.h("Ali"), items[30]["id"]).status_code == 201


# ───────── US-08: kısıtlı ilanlar ─────────


@pytest.fixture
def universities(session_factory) -> tuple[uuid.UUID, uuid.UUID]:
    itu, boun = uuid.uuid4(), uuid.uuid4()
    with session_factory() as db:
        db.add(University(id=itu, name="İstanbul Teknik Üniversitesi"))
        db.add(University(id=boun, name="Boğaziçi Üniversitesi"))
        db.commit()
    return itu, boun


def test_us08_s1_verified_students_only(client, people, universities):
    item = new_listing(client, people.add("Ece"), audience="verified_students")
    ali = people.add("Ali")

    body = assert_problem(join(client, ali, item["id"]), 403, "RESTRICTED_LISTING")
    assert "verified students" in body["detail"]

    people.verify_student("Ali", universities[0])
    assert join(client, ali, item["id"]).status_code == 201


def test_us08_s2_one_university(client, people, universities):
    itu, boun = universities
    item = new_listing(
        client, people.add("Ece"), audience="one_university", restrictedUniversityId=str(itu)
    )
    other = people.add("Mert")
    people.verify_student("Mert", boun)
    student = people.add("Kaan")
    people.verify_student("Kaan", itu)

    body = assert_problem(join(client, other, item["id"]), 403, "RESTRICTED_LISTING")
    assert "İstanbul Teknik Üniversitesi" in body["detail"]
    assert join(client, student, item["id"]).status_code == 201


# ───────── #28'den kalanlar ─────────


def test_us10_s2_capacity_below_participant_count(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, joinMode="open", capacity=6)
    for name in ("A", "B", "C", "D", "E"):
        joined(client, people.add(name), item["id"])

    response = client.patch(f"{LISTINGS}/{item['id']}", json={"capacity": 5}, headers=organizer)

    body = assert_problem(response, 409, "CAPACITY_BELOW_PARTICIPANTS")
    assert "approved participants" in body["detail"]


def test_us12_s2_approved_participant_sees_the_exact_point(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer)
    ali = people.add("Ali")
    request = joined(client, ali, item["id"])
    pending_view = listing(client, item["id"], ali)
    assert pending_view["exactLocation"] is None
    assert pending_view["viewer"] == {
        "role": "applicant",
        "joinRequestId": request["id"],
        "joinRequestStatus": "pending",
        "removalReason": None,
    }

    act(client, organizer, request["id"], "approve")

    approved_view = listing(client, item["id"], ali)
    assert approved_view["exactLocation"]["address"] == item["exactLocation"]["address"]
    assert approved_view["viewer"]["role"] == "participant"


def test_us11_cancel_counts_the_users_to_notify(client, people, clock):
    organizer = people.add("Ece")
    item = new_listing(
        client, organizer, joinMode="open", capacity=3, startTime=starts_in(clock, hours=10)
    )
    for name in ("A", "B", "C"):
        joined(client, people.add(name), item["id"])  # 2 onaylı, 1 bekleme listesinde

    body = client.post(f"{LISTINGS}/{item['id']}/cancel", headers=organizer).json()

    assert body["notifiedUsers"] == 3
    # FR-37: onaylı katılımcısı olan ilanı 24 saatten az kala iptal etmek geç iptaldir.
    assert body["lateCancellation"] is True


def test_us43_pending_limit_does_not_block_open_listings(client, people):
    """FR-55.1: 10 bekleyen isteği olan kullanıcı, doğrudan onaylanacağı açık ilana katılabilir."""
    items = listings_by_many_organizers(client, people, 10)
    ali = people.add("Ali")
    for item in items:
        joined(client, ali, item["id"])
    open_listing = new_listing(client, people.add("Açık"), joinMode="open")

    assert joined(client, ali, open_listing["id"])["status"] == "approved"
