"""US-09 (FR-10) ve US-36-S1 kabul testleri: ilan yayımlama
(tests/features/t06_activity_listings.feature)."""

import pytest

from .conftest import (
    BELGRAD,
    HIKING,
    LISTINGS,
    assert_problem,
    create_listing,
    created,
    field_errors,
    listing_body,
    listing_count,
)


def test_us09_s1_publish_a_valid_listing(client, organizer):
    response = create_listing(client, organizer)

    assert response.status_code == 201, response.text
    listing = response.json()
    assert listing["status"] == "open"
    assert listing["moderationStatus"] == "visible"
    assert response.headers["location"] == f"{LISTINGS}/{listing['id']}"
    assert listing["title"] == "Belgrad Ormanı sabah yürüyüşü"
    assert listing["category"] == {"id": str(HIKING), "name": "Hiking"}
    assert listing["startTime"] == "2026-11-28T09:00:00+03:00"
    assert listing["durationMinutes"] == 180
    assert listing["capacity"] == 8
    assert listing["placesLeft"] == 7  # kapasiteye organizatör dahil (FR-24)
    assert listing["waitlistOnly"] is False
    assert listing["difficulty"] == "beginner"
    assert listing["requirements"] == "Rahat yürüyüş ayakkabısı ve su."
    assert listing["cost"] == {"type": "free", "amountPerPerson": None, "currency": None}
    assert listing["joinMode"] == "approval_required"
    assert listing["audience"] == "everyone"
    assert listing["restrictedUniversity"] is None
    assert listing["organizer"]["displayName"] == "Ece Organizatör"
    assert listing["viewer"]["role"] == "organizer"
    assert listing["publicArea"]["district"] == "Sarıyer"
    assert listing["publicArea"]["city"] == "İstanbul"
    # Organizatör tam noktayı görür (FR-13).
    assert listing["exactLocation"] == BELGRAD


def test_us09_s1_listing_can_be_read_back(client, organizer):
    listing = created(client, organizer)

    response = client.get(f"{LISTINGS}/{listing['id']}", headers=organizer)

    assert response.status_code == 200
    assert response.json() == listing


def test_us09_s1_estimated_cost(client, organizer):
    listing = created(
        client, organizer, cost={"type": "estimated", "amountPerPerson": 350}, title="Laser tag"
    )

    assert listing["cost"] == {"type": "estimated", "amountPerPerson": 350.0, "currency": "TRY"}


def test_us09_s2_start_time_in_the_past(client, organizer, session_factory):
    response = create_listing(client, organizer, startTime="2026-11-20T08:59:00Z")

    assert field_errors(response) == {"startTime": "The start time must be in the future"}
    assert listing_count(session_factory) == 0


@pytest.mark.parametrize("start", ["9999-12-31T23:59:59Z", "2206-11-28T09:00:00Z"])
def test_start_time_more_than_a_year_ahead(client, organizer, session_factory, start):
    """9999 yılı İstanbul saatine çevrilemiyor ve Discover'ı herkes için 500'e düşürüyordu."""
    response = create_listing(client, organizer, startTime=start)

    assert field_errors(response) == {
        "startTime": "The start time can be at most one year from now."
    }
    assert listing_count(session_factory) == 0
    assert client.get(LISTINGS).status_code == 200


@pytest.mark.parametrize("capacity", [1, 0, -3])
def test_us09_s3_capacity_below_two(client, organizer, capacity, session_factory):
    response = create_listing(client, organizer, capacity=capacity)

    assert "capacity" in field_errors(response)
    assert listing_count(session_factory) == 0


@pytest.mark.parametrize(
    "missing",
    [
        "title",
        "categoryId",
        "description",
        "startTime",
        "durationMinutes",
        "location",
        "capacity",
        "difficulty",
        "cost",
        "joinMode",
    ],
)
def test_us09_missing_required_field(client, organizer, missing):
    body = listing_body()
    del body[missing]

    response = client.post(LISTINGS, json=body, headers=organizer)

    assert missing in field_errors(response)


def test_us36_s1_join_mode_must_be_chosen(client, organizer):
    body = listing_body()
    del body["joinMode"]

    assert "joinMode" in field_errors(client.post(LISTINGS, json=body, headers=organizer))
    assert created(client, organizer, joinMode="open")["joinMode"] == "open"


@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"title": "ab"}, "title"),
        ({"title": "   "}, "title"),
        ({"description": ""}, "description"),
        ({"durationMinutes": 10}, "durationMinutes"),
        ({"durationMinutes": 14}, "durationMinutes"),
        ({"durationMinutes": 1441}, "durationMinutes"),
        ({"capacity": 101}, "capacity"),
        ({"difficulty": "expert"}, "difficulty"),
        ({"joinMode": "first_come"}, "joinMode"),
        ({"requirements": "x" * 501}, "requirements"),
        ({"location": {**BELGRAD, "lat": 91}}, "location.lat"),
        ({"location": {**BELGRAD, "address": ""}}, "location.address"),
        ({"startTime": "2026-11-28T09:00:00"}, "startTime"),  # saat dilimi yok
        ({"cost": {"type": "estimated"}}, "cost"),
        ({"cost": {"type": "free", "amountPerPerson": 50}}, "cost"),
        ({"cost": {"type": "estimated", "amountPerPerson": -1}}, "cost.amountPerPerson"),
    ],
)
def test_us09_invalid_values_are_refused(client, organizer, overrides, field, session_factory):
    response = create_listing(client, organizer, **overrides)

    assert field in field_errors(response)
    assert listing_count(session_factory) == 0


@pytest.mark.parametrize(
    "overrides",
    [
        {"title": "x" * 3},
        {"title": "x" * 100},
        {"capacity": 2},
        {"capacity": 100},
        {"durationMinutes": 15},
        {"durationMinutes": 1440},
    ],
    ids=["title-3", "title-100", "capacity-2", "capacity-100", "duration-15", "duration-1440"],
)
def test_us09_boundary_values_are_accepted(client, organizer, overrides):
    listing = created(client, organizer, **overrides)

    assert {key: listing[key] for key in overrides} == overrides


def test_us09_title_over_100_characters_is_refused(client, organizer, session_factory):
    response = create_listing(client, organizer, title="x" * 101)

    assert "title" in field_errors(response)
    assert listing_count(session_factory) == 0


def test_us09_unknown_category(client, organizer):
    response = create_listing(client, organizer, categoryId="00000000-0000-4000-8000-000000000000")

    assert field_errors(response) == {"categoryId": "Choose one of the categories."}


def test_us09_sign_in_required(client, clock):
    assert_problem(client.post(LISTINGS, json=listing_body()), 401, "UNAUTHENTICATED")


def test_us09_empty_requirements_are_stored_as_none(client, organizer):
    assert created(client, organizer, requirements="  ")["requirements"] is None


def test_us09_flagged_text_is_put_under_review(client, organizer, other_user):
    """FR-44, FR-45 (US-28-S1): işaretlenen ilan yayımlanmaz, incelemeye alınır."""
    listing = created(client, organizer, description="Salak olan gelmesin.")

    assert listing["status"] == "under_review"
    assert listing["moderationStatus"] == "under_review"
    # Organizatör görür, diğerleri görmez.
    assert client.get(f"{LISTINGS}/{listing['id']}", headers=organizer).status_code == 200
    response = client.get(f"{LISTINGS}/{listing['id']}", headers=other_user)
    assert_problem(response, 404, "NOT_FOUND")
