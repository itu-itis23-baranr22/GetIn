"""US-43-S2 (FR-55): günde en fazla 5 yeni ilan (tests/features/t06_activity_listings.feature).

İstek sınırları (US-43-S1, S3, S4) katılım akışıyla (#34) test edilecek.
"""

from .conftest import (
    LISTINGS,
    assert_problem,
    create_listing,
    created,
    listing_count,
    sign_up,
)


def test_us43_s2_too_many_listings_in_one_day(client, organizer, session_factory):
    for number in range(5):
        created(client, organizer, title=f"Yürüyüş {number + 1}")

    response = create_listing(client, organizer, title="Altıncı ilan")

    body = assert_problem(response, 429, "DAILY_LIMIT_REACHED")
    assert "tomorrow" in body["detail"]
    assert listing_count(session_factory) == 5


def test_us43_s2_cancelled_listings_still_count(client, organizer):
    for number in range(5):
        listing = created(client, organizer, title=f"Yürüyüş {number + 1}")
        client.post(f"{LISTINGS}/{listing['id']}/cancel", headers=organizer)

    assert_problem(create_listing(client, organizer), 429, "DAILY_LIMIT_REACHED")


def test_us43_s2_publishing_is_possible_again_the_next_day(client, organizer, clock):
    for number in range(5):
        created(client, organizer, title=f"Yürüyüş {number + 1}")

    # 09:00 UTC'de (İstanbul 12:00) başladık; İstanbul'da gün 21:00 UTC'de değişir.
    clock.advance(hours=11, minutes=59)
    assert_problem(create_listing(client, organizer), 429, "DAILY_LIMIT_REACHED")

    clock.advance(minutes=1)
    assert create_listing(client, organizer).status_code == 201


def test_us43_s2_limit_is_per_user(client, organizer):
    for number in range(5):
        created(client, organizer, title=f"Yürüyüş {number + 1}")

    someone_else = sign_up(client, "someone@example.com")

    assert create_listing(client, someone_else).status_code == 201
