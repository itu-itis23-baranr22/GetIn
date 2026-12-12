"""Katılım testleri (#34). Auth ve ilan testlerinin fixture'larını kullanır."""

from datetime import timedelta

import pytest
from sqlalchemy import text

from app.schemas.common import ISTANBUL

from ..auth.conftest import API, PASSWORD, assert_problem, auth_header, login, register
from ..listings import conftest as listing_fixtures
from ..listings.conftest import LISTINGS, listing_body

client = listing_fixtures.client
clock = listing_fixtures.clock
session_factory = listing_fixtures.session_factory
seed_categories = listing_fixtures.seed_categories
keyword_moderation = listing_fixtures.keyword_moderation

__all__ = ["API", "LISTINGS", "PASSWORD", "assert_problem", "listing_body"]


class People:
    """Test kullanıcıları. `h(name)` her çağrıda yeniden giriş yapar; saat günlerce ileri
    alındığında 24 saatlik token'ın süresi dolmasın diye."""

    def __init__(self, client, session_factory) -> None:
        self.client = client
        self.session_factory = session_factory
        self.emails: dict[str, str] = {}

    def add(self, name: str) -> dict[str, str]:
        email = f"{name.lower()}@example.com"
        response = register(self.client, email=email, name=name)
        assert response.status_code == 201, response.text
        self.emails[name] = email
        return auth_header(response.json()["accessToken"])

    def h(self, name: str) -> dict[str, str]:
        response = login(self.client, email=self.emails[name], password=PASSWORD)
        assert response.status_code == 200, response.text
        return auth_header(response.json()["accessToken"])

    def verify_student(self, name: str, university_id) -> None:
        """Okul doğrulaması (#29) yerine doğrudan veritabanında işaretler."""
        with self.session_factory() as db:
            db.execute(
                text("UPDATE users SET verified_university_id = :u WHERE email = :e"),
                {"u": university_id.hex, "e": self.emails[name]},
            )
            db.commit()


@pytest.fixture
def people(client, clock, session_factory) -> People:
    return People(client, session_factory)


def starts_in(clock, **delta) -> str:
    return (clock.current + timedelta(**delta)).astimezone(ISTANBUL).isoformat()


def new_listing(client, headers, **overrides) -> dict:
    response = client.post(LISTINGS, json=listing_body(**overrides), headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def join(client, headers, listing_id, message=None):
    body = {"message": message} if message is not None else None
    return client.post(f"{LISTINGS}/{listing_id}/join-requests", json=body, headers=headers)


def joined(client, headers, listing_id, message=None) -> dict:
    response = join(client, headers, listing_id, message)
    assert response.status_code == 201, response.text
    return response.json()


def act(client, headers, request_id, action, body=None):
    return client.post(f"{API}/join-requests/{request_id}/{action}", json=body, headers=headers)


def requests_of(client, headers, listing_id, **params) -> list[dict]:
    response = client.get(f"{LISTINGS}/{listing_id}/join-requests", params=params, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["items"]


def listing(client, listing_id, headers=None) -> dict:
    return client.get(f"{LISTINGS}/{listing_id}", headers=headers or {}).json()


def statuses(items: list[dict]) -> list[tuple[str, str]]:
    return [(item["applicant"]["displayName"], item["status"]) for item in items]
