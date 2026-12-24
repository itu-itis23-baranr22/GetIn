"""US-10 (FR-11) kabul testleri: ilanı düzenleme (tests/features/t06_activity_listings.feature).

US-10-S1'deki bildirim kısmı bildirim servisiyle (#42), US-10-S2 (kapasite < onaylı
katılımcı) katılım akışıyla (#34) test edilecek.
"""

import pytest

from app.moderation import ModerationService

from .conftest import (
    CLIMBING,
    LISTINGS,
    MODA,
    assert_problem,
    created,
    field_errors,
)


def patch(client, headers, listing_id, body):
    return client.patch(f"{LISTINGS}/{listing_id}", json=body, headers=headers)


def test_us10_s1_change_time_and_location(client, organizer):
    listing = created(client, organizer)

    response = patch(
        client,
        organizer,
        listing["id"],
        {"startTime": "2026-11-29T10:30:00+03:00", "location": MODA},
    )

    assert response.status_code == 200, response.text
    updated = response.json()
    assert updated["startTime"] == "2026-11-29T10:30:00+03:00"
    assert updated["exactLocation"] == MODA
    assert updated["publicArea"]["district"] == "Kadıköy"
    # Gönderilmeyen alanlar değişmez.
    assert updated["title"] == listing["title"]
    assert updated["requirements"] == listing["requirements"]
    assert updated["createdAt"] == listing["createdAt"]


def test_us10_change_other_fields(client, organizer, clock):
    listing = created(client, organizer)
    clock.advance(minutes=5)

    updated = patch(
        client,
        organizer,
        listing["id"],
        {
            "title": "Kaya tırmanışı",
            "categoryId": str(CLIMBING),
            "capacity": 4,
            "difficulty": "advanced",
            "requirements": None,
            "cost": {"type": "estimated", "amountPerPerson": 120.5},
            "joinMode": "open",
        },
    ).json()

    assert updated["title"] == "Kaya tırmanışı"
    assert updated["category"]["name"] == "Climbing"
    assert updated["capacity"] == 4
    assert updated["placesLeft"] == 3
    assert updated["difficulty"] == "advanced"
    assert updated["requirements"] is None
    assert updated["cost"] == {"type": "estimated", "amountPerPerson": 120.5, "currency": "TRY"}
    assert updated["joinMode"] == "open"
    assert updated["updatedAt"] != listing["updatedAt"]


def test_us03_s1_only_the_organizer_can_edit(client, organizer, other_user):
    listing = created(client, organizer)

    response = patch(client, other_user, listing["id"], {"title": "Benim ilanım"})

    assert_problem(response, 403, "FORBIDDEN")
    assert client.get(f"{LISTINGS}/{listing['id']}").json()["title"] == listing["title"]


def test_us10_sign_in_required(client, organizer):
    listing = created(client, organizer)

    assert_problem(patch(client, {}, listing["id"], {"title": "Yeni"}), 401, "UNAUTHENTICATED")


def test_us10_unknown_listing(client, organizer):
    response = patch(
        client, organizer, "00000000-0000-4000-8000-000000000000", {"title": "Yeni başlık"}
    )

    assert_problem(response, 404, "NOT_FOUND")


def test_us10_not_editable_after_start(client, organizer, clock):
    listing = created(client, organizer, startTime="2026-11-20T15:00:00+03:00")
    clock.advance(hours=3)  # 12:00 UTC = başlangıç

    response = patch(client, organizer, listing["id"], {"title": "Geç kalan düzenleme"})

    assert_problem(response, 409, "LISTING_NOT_EDITABLE")


def test_us10_not_editable_after_cancellation(client, organizer):
    listing = created(client, organizer)
    client.post(f"{LISTINGS}/{listing['id']}/cancel", headers=organizer)

    response = patch(client, organizer, listing["id"], {"title": "İptalden sonra"})

    assert_problem(response, 409, "LISTING_NOT_EDITABLE")


def test_us10_new_start_time_must_be_in_the_future(client, organizer):
    listing = created(client, organizer)

    response = patch(client, organizer, listing["id"], {"startTime": "2026-11-19T10:00:00Z"})

    assert field_errors(response) == {"startTime": "The start time must be in the future"}


@pytest.mark.parametrize("field", ["title", "capacity", "joinMode", "location", "cost"])
def test_us10_required_fields_cannot_be_emptied(client, organizer, field):
    listing = created(client, organizer)

    assert field in field_errors(patch(client, organizer, listing["id"], {field: None}))


def test_us10_empty_change_is_refused(client, organizer):
    listing = created(client, organizer)

    assert "body" in field_errors(patch(client, organizer, listing["id"], {}))


def test_us10_club_id_cannot_be_changed(client, organizer):
    listing = created(client, organizer)

    response = patch(
        client, organizer, listing["id"], {"clubId": "00000000-0000-4000-8000-000000000000"}
    )

    # Bilinmeyen alan yok sayılır; başka alan gönderilmediği için değişiklik boştur.
    assert "body" in field_errors(response)


def test_us08_switching_away_from_one_university_removes_the_restriction(client, organizer, itu):
    listing = created(client, organizer, audience="one_university", restrictedUniversityId=str(itu))

    updated = patch(client, organizer, listing["id"], {"audience": "verified_students"}).json()

    assert updated["audience"] == "verified_students"
    assert updated["restrictedUniversity"] is None


def test_us08_switching_to_one_university_requires_a_university(client, organizer, itu):
    listing = created(client, organizer)

    response = patch(client, organizer, listing["id"], {"audience": "one_university"})
    assert list(field_errors(response)) == ["restrictedUniversityId"]

    updated = patch(
        client,
        organizer,
        listing["id"],
        {"audience": "one_university", "restrictedUniversityId": str(itu)},
    ).json()
    assert updated["restrictedUniversity"]["id"] == str(itu)


def test_us10_edited_text_is_checked_again(client, organizer, other_user):
    """FR-44, US-28-S6: düzenlenen metin yeniden denetlenir."""
    listing = created(client, organizer)

    updated = patch(client, organizer, listing["id"], {"description": "Salak olan gelmesin."})

    assert updated.json()["status"] == "under_review"
    assert_problem(client.get(f"{LISTINGS}/{listing['id']}", headers=other_user), 404, "NOT_FOUND")


def test_us10_changing_only_the_time_does_not_recheck_text(client, organizer, monkeypatch):
    listing = created(client, organizer)
    calls = []
    monkeypatch.setattr(ModerationService, "check", lambda self, ref: calls.append(ref))

    patch(client, organizer, listing["id"], {"startTime": "2026-11-29T09:00:00+03:00"})

    assert calls == []


def test_start_time_cannot_move_more_than_a_year_ahead(client, organizer):
    listing = created(client, organizer)

    response = patch(client, organizer, listing["id"], {"startTime": "9999-12-31T23:59:59Z"})

    assert field_errors(response) == {
        "startTime": "The start time can be at most one year from now."
    }
