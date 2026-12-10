"""NUL characters in request texts at the endpoints (#88).

A text with NUL used to pass validation: SQLite (these tests) saved it, PostgreSQL refused it and
the API answered 500. Now the request is refused with 422 and the field name before anything is
saved. test_nul_characters_postgres.py sends the same requests to PostgreSQL.
"""

import pytest
from sqlalchemy import text

from ..auth.conftest import API, auth_header, register
from ..listings.conftest import BELGRAD, LISTINGS, listing_body
from ..participation import conftest as participation_fixtures
from .conftest import NUL_REQUESTS, assert_nul_refused

# App, database, clock, categories and keyword moderation (autouse), users.
client = participation_fixtures.client
clock = participation_fixtures.clock
session_factory = participation_fixtures.session_factory
seed_categories = participation_fixtures.seed_categories
keyword_moderation = participation_fixtures.keyword_moderation
people = participation_fixtures.people


@pytest.mark.parametrize(("send", "field"), NUL_REQUESTS)
def test_text_with_nul_is_refused_with_422(client, people, send, field):
    assert_nul_refused(send(client, people), field)


def test_texts_without_nul_are_saved_unchanged(client, people, session_factory):
    """Turkish letters, emoji, line breaks and the visible symbol for NUL (U+2400) pass."""
    registered = register(client, email="cagla@example.com", name="Çağla Şahin 🌲")
    assert registered.status_code == 201, registered.text
    assert registered.json()["user"]["displayName"] == "Çağla Şahin 🌲"
    cagla = auth_header(registered.json()["accessToken"])

    bio = "İstanbul'da doğa yürüyüşü 🥾⛰️\nHafta sonları müsaidim. ␀"
    profile = client.patch(
        f"{API}/users/me", json={"displayName": "Ömer Güneş ✨", "bio": bio}, headers=cagla
    )
    assert profile.status_code == 200, profile.text
    assert (profile.json()["displayName"], profile.json()["bio"]) == ("Ömer Güneş ✨", bio)

    description = "Kolay tempolu 8 km 🥾\nArdından çay ve simit ☕"
    created = client.post(
        LISTINGS,
        json=listing_body(
            title="Gün doğumu yürüyüşü 🌅",
            description=description,
            location={**BELGRAD, "address": "Neşet Suyu girişi, Bahçeköy 🌳"},
        ),
        headers=cagla,
    )
    assert created.status_code == 201, created.text
    listing = created.json()
    assert listing["title"] == "Gün doğumu yürüyüşü 🌅"
    assert listing["description"] == description
    assert listing["exactLocation"]["address"] == "Neşet Suyu girişi, Bahçeköy 🌳"

    message = client.post(
        f"{LISTINGS}/{listing['id']}/messages",
        json={"body": "Otoparkta 8:45'te buluşalım mı? 🚗"},
        headers=cagla,
    )
    assert message.status_code == 201, message.text
    assert message.json()["body"] == "Otoparkta 8:45'te buluşalım mı? 🚗"

    reported = client.post(
        f"{API}/reports",
        json={
            "targetType": "listing",
            "targetId": listing["id"],
            "reason": "other",
            "comment": "Fiyat yazılmamış 🤔",
        },
        headers=people.add("Ali"),
    )
    assert reported.status_code == 201, reported.text
    with session_factory() as db:
        assert db.execute(text("SELECT comment FROM reports")).scalar_one() == "Fiyat yazılmamış 🤔"
