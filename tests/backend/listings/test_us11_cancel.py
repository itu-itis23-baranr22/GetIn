"""US-11 (FR-12) kabul testleri: ilanı iptal etme (tests/features/t06_activity_listings.feature).

Katılımcılara bildirim (US-11-S1'in son adımı) bildirim servisiyle (#42), keşiften çıkma
keşif uç noktasıyla (WBS-8.1) test edilecek.
"""

from .conftest import LISTINGS, assert_problem, created


def cancel(client, headers, listing_id, body=None):
    return client.post(f"{LISTINGS}/{listing_id}/cancel", json=body, headers=headers)


def test_us11_s1_cancel_an_activity(client, organizer, other_user):
    listing = created(client, organizer)

    response = cancel(client, organizer, listing["id"], {"reason": "Hava durumu nedeniyle."})

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["listing"]["status"] == "cancelled"
    assert body["listing"]["cancelledAt"] == "2026-11-20T12:00:00+03:00"
    assert body["lateCancellation"] is False
    assert body["notifiedUsers"] == 0
    # İptal edilen ilan herkes için "cancelled" görünür.
    seen_by_other = client.get(f"{LISTINGS}/{listing['id']}", headers=other_user).json()
    assert seen_by_other["status"] == "cancelled"


def test_us11_s1_reason_is_optional(client, organizer):
    listing = created(client, organizer)

    response = client.post(f"{LISTINGS}/{listing['id']}/cancel", headers=organizer)

    assert response.status_code == 200, response.text
    assert response.json()["listing"]["status"] == "cancelled"


def test_us11_s2_past_activity(client, organizer, clock):
    listing = created(client, organizer, startTime="2026-11-20T13:00:00+03:00")
    clock.advance(hours=5)

    assert_problem(cancel(client, organizer, listing["id"]), 409, "LISTING_NOT_EDITABLE")


def test_us11_cannot_cancel_twice(client, organizer):
    listing = created(client, organizer)
    cancel(client, organizer, listing["id"])

    assert_problem(cancel(client, organizer, listing["id"]), 409, "LISTING_NOT_EDITABLE")


def test_us03_s1_only_the_organizer_can_cancel(client, organizer, other_user):
    listing = created(client, organizer)

    assert_problem(cancel(client, other_user, listing["id"]), 403, "FORBIDDEN")
    assert client.get(f"{LISTINGS}/{listing['id']}").json()["status"] == "open"


def test_us11_reason_is_limited(client, organizer):
    listing = created(client, organizer)

    response = cancel(client, organizer, listing["id"], {"reason": "x" * 301})

    assert_problem(response, 422, "VALIDATION_FAILED")
