"""backend/scripts/seed_demo.py: the seed users get recommendations (done condition of #35),
and the script can be run again."""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import func, select

from app.models.listing import Listing
from app.models.participation import JoinRequest
from app.models.user import User, UserInterest

from .conftest import API, ids, recommend

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "backend" / "scripts"))
import seed_demo  # noqa: E402


@pytest.fixture
def seeded(session_factory, clock):
    for _ in range(2):  # the second run updates the same rows
        with session_factory() as db:
            seed_demo.seed(db, clock.now())


def sign_in(client, email: str) -> dict[str, str]:
    response = client.post(
        f"{API}/auth/login", json={"email": email, "password": seed_demo.SEED_PASSWORD}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['accessToken']}"}


def test_seed_can_be_run_again(session_factory, seeded):
    with session_factory() as db:
        count = lambda model: db.scalar(select(func.count()).select_from(model))  # noqa: E731
        assert count(User) == len(seed_demo.USERS) + len(seed_demo.ORGANIZERS)
        assert count(Listing) == len(seed_demo.LISTINGS) == 20
        assert count(UserInterest) == sum(len(user.interests) for user in seed_demo.USERS)
        assert count(JoinRequest) == 1


def test_seed_listings_are_turkish_and_english_in_every_category(seeded):
    categories = {listing.category for listing in seed_demo.LISTINGS}
    assert len(categories) == 10
    assert any("ı" in listing.title or "ş" in listing.title for listing in seed_demo.LISTINGS)
    assert any(
        listing.title.startswith(("Outdoor", "Board", "Day")) for listing in seed_demo.LISTINGS
    )


@pytest.mark.parametrize(
    "email,basis",
    [
        ("seed-deniz@example.com", "interests"),
        ("seed-mert@example.com", "interests"),
        ("seed-ayse@example.com", "interests_and_history"),
    ],
)
def test_seed_users_get_recommendations(client, seeded, email, basis):
    """Before the embedding job ran: the category fallback still recommends (NFR-11)."""
    body = recommend(client, sign_in(client, email))

    assert body["basis"] == basis
    assert 1 <= len(body["items"]) <= 10


def test_seed_user_without_interests_gets_an_empty_list(client, seeded):
    body = recommend(client, sign_in(client, "seed-zeynep@example.com"))

    assert ids(body) == []


def test_joined_listing_is_not_recommended(client, seeded):
    body = recommend(client, sign_in(client, "seed-ayse@example.com"))

    assert seed_demo.seed_id("belgrad-hike") not in ids(body)


@pytest.mark.parametrize("password", [None, "short", seed_demo.SEED_PASSWORD])
def test_a_remote_database_needs_its_own_password(monkeypatch, capsys, password):
    """SEED_PASSWORD is in this public repository: anyone could sign in with it."""
    url = "postgresql+psycopg://u:p@db.example.com/getin"
    monkeypatch.setattr(seed_demo, "get_settings", lambda: SimpleNamespace(database_url=url))
    monkeypatch.setattr(seed_demo, "seed", lambda *_: pytest.fail("seeded"))
    monkeypatch.setattr(sys, "argv", ["seed_demo.py", "--allow-remote"])
    monkeypatch.delenv("SEED_DEMO_PASSWORD", raising=False)
    if password is not None:
        monkeypatch.setenv("SEED_DEMO_PASSWORD", password)

    assert seed_demo.main() == 2
    assert "SEED_DEMO_PASSWORD" in capsys.readouterr().out
