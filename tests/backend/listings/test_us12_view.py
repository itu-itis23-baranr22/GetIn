"""US-12 (FR-13) kabul testleri: buluşma noktası onaydan önce gizli
(tests/features/t06_activity_listings.feature).

Onaylı katılımcının tam noktayı görmesi (US-12-S2) ve ayrılınca görmemesi (US-12-S5)
katılım akışıyla (#34), mesafeler (US-12-S4) keşifle (WBS-8.1) test edilecek.
"""

import json

from app.services.geo import resolve_public_area

from .conftest import BELGRAD, LISTINGS, assert_problem, auth_header, created


def test_us12_s1_details_before_approval(client, organizer, other_user):
    listing = created(client, organizer)

    for headers in ({}, other_user):  # giriş yapmamış ziyaretçi ve başka kullanıcı
        response = client.get(f"{LISTINGS}/{listing['id']}", headers=headers)

        assert response.status_code == 200
        seen = response.json()
        assert seen["exactLocation"] is None
        assert seen["viewer"]["role"] == "none"
        for field in ("category", "startTime", "capacity", "placesLeft", "difficulty", "cost"):
            assert seen[field] == listing[field]
        assert seen["requirements"] == listing["requirements"]
        assert seen["publicArea"]["district"] == "Sarıyer"


def test_us12_s3_s4_no_exact_coordinates_in_the_response(client, organizer):
    listing = created(client, organizer)

    raw = client.get(f"{LISTINGS}/{listing['id']}").text

    assert str(BELGRAD["lat"]) not in raw
    assert str(BELGRAD["lng"]) not in raw
    assert BELGRAD["address"] not in json.loads(raw).values()


def test_us12_s3_public_area_centre_does_not_depend_on_the_point(client, organizer):
    """Bölge merkezi sabittir: noktayı biraz kaydırmak merkezi değiştirmez."""
    first = created(client, organizer)
    moved = created(client, organizer, location={**BELGRAD, "lat": 41.1810, "lng": 28.9900})

    assert first["publicArea"] == moved["publicArea"]
    area = resolve_public_area(BELGRAD["lat"], BELGRAD["lng"])
    assert first["publicArea"]["center"] == {"lat": area.center_lat, "lng": area.center_lng}


def test_us12_organizer_sees_the_exact_point(client, organizer):
    listing = created(client, organizer)

    seen = client.get(f"{LISTINGS}/{listing['id']}", headers=organizer).json()

    assert seen["exactLocation"] == BELGRAD
    assert seen["viewer"]["role"] == "organizer"


def test_unknown_listing(client):
    response = client.get(f"{LISTINGS}/00000000-0000-4000-8000-000000000000")

    assert_problem(response, 404, "NOT_FOUND")


def test_invalid_token_is_refused_even_though_sign_in_is_optional(client, organizer):
    listing = created(client, organizer)

    response = client.get(f"{LISTINGS}/{listing['id']}", headers=auth_header("garbage"))

    assert_problem(response, 401, "UNAUTHENTICATED")


def test_status_becomes_started_at_the_start_time(client, organizer, clock):
    listing = created(client, organizer, startTime="2026-11-20T14:00:00+03:00")

    clock.advance(hours=2)

    assert client.get(f"{LISTINGS}/{listing['id']}").json()["status"] == "started"
