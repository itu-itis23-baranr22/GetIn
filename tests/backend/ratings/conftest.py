"""Yoklama, puanlama, güven puanı, engelleme ve itiraz testleri (#49). Katılım testlerinin
fixture'larını kullanır.

FakeClock 2026-11-20 09:00 UTC'de başlar. `Activity` iki gün sonra başlayan, 2 saat süren, onaysız
katılımlı bir ilan kurar; `finish()` saati bitişin hemen sonrasına alır.
"""

from datetime import timedelta

import pytest
from sqlalchemy import text

from app.core import clock as app_clock
from app.services import rating_service

from ..participation import conftest as participation_fixtures
from ..participation.conftest import (
    API,
    LISTINGS,
    act,
    assert_problem,
    join,
    joined,
    new_listing,
    starts_in,
)

client = participation_fixtures.client
clock = participation_fixtures.clock
session_factory = participation_fixtures.session_factory
seed_categories = participation_fixtures.seed_categories
keyword_moderation = participation_fixtures.keyword_moderation
people = participation_fixtures.people

__all__ = [
    "API",
    "LISTINGS",
    "act",
    "assert_problem",
    "join",
    "joined",
    "new_listing",
    "starts_in",
]

DURATION_MINUTES = 120
STARTS_AFTER = timedelta(days=2)


class Activity:
    """Organizatör + açık katılımlı katılımcılar. Kimlikler adlarla tutulur."""

    def __init__(self, client, clock, people, organizer: str, participants: list[str], **extra):
        self.client, self.clock, self.people = client, clock, people
        self.organizer = organizer
        for name in [organizer, *participants]:
            if name not in people.emails:
                people.add(name)
        self.start = clock.current + STARTS_AFTER
        body = {
            "joinMode": "open",
            "capacity": max(len(participants) + 1, 2),
            "durationMinutes": DURATION_MINUTES,
            "startTime": starts_in(clock, days=STARTS_AFTER.days),
            **extra,
        }
        self.listing = new_listing(client, people.h(organizer), **body)
        self.id = self.listing["id"]
        self.requests = {
            name: joined(client, people.h(name), self.id)["id"] for name in participants
        }
        self.user_ids = {name: user_id(client, people, name) for name in [organizer, *participants]}

    @property
    def end(self):
        return self.start + timedelta(minutes=DURATION_MINUTES)

    def finish(self, after=timedelta(minutes=1)) -> None:
        """Saati bitişin `after` sonrasına alır."""
        self.clock.current = self.end + after

    def finalize(self) -> None:
        """Yoklama kesinleşir, puanlama penceresi açılır (bitişten 24 saat sonra)."""
        self.clock.current = self.end + timedelta(hours=24, minutes=1)

    def close_window(self) -> None:
        """Puanlama penceresi kapanır (bitişten 72 saat sonra)."""
        self.clock.current = self.end + timedelta(hours=72, minutes=1)

    def mark(self, entries: dict[str, str], by: str | None = None):
        body = {
            "entries": [
                {"userId": self.user_ids[name], "status": status}
                for name, status in entries.items()
            ]
        }
        return self.client.put(
            f"{LISTINGS}/{self.id}/attendance",
            json=body,
            headers=self.people.h(by or self.organizer),
        )

    def rate(self, rater: str, ratee: str, stars: int = 4):
        return self.client.post(
            f"{LISTINGS}/{self.id}/ratings",
            json={"rateeId": self.user_ids[ratee], "stars": stars},
            headers=self.people.h(rater),
        )

    def tasks(self, name: str):
        return self.client.get(f"{LISTINGS}/{self.id}/ratings/mine", headers=self.people.h(name))

    def dispute(self, name: str, explanation: str = "Oradaydım, organizatör yanlış işaretledi."):
        return self.client.post(
            f"{LISTINGS}/{self.id}/no-show-dispute",
            json={"explanation": explanation},
            headers=self.people.h(name),
        )


@pytest.fixture
def activity(client, clock, people):
    def make(organizer="Ece", participants=("Ali", "Bora", "Can"), **extra) -> Activity:
        return Activity(client, clock, people, organizer, list(participants), **extra)

    return make


def user_id(client, people, name: str) -> str:
    response = client.get(f"{API}/users/me", headers=people.h(name))
    assert response.status_code == 200, response.text
    return response.json()["id"]


def me(client, people, name: str) -> dict:
    response = client.get(f"{API}/users/me", headers=people.h(name))
    assert response.status_code == 200, response.text
    return response.json()


def profile(client, people, viewer: str, name: str) -> dict:
    response = client.get(f"{API}/users/{user_id(client, people, name)}", headers=people.h(viewer))
    assert response.status_code == 200, response.text
    return response.json()


def notifications(client, people, name: str) -> list[dict]:
    response = client.get(f"{API}/notifications", headers=people.h(name))
    assert response.status_code == 200, response.text
    return response.json()["items"]


def of_type(items: list[dict], type_: str) -> list[dict]:
    return [item for item in items if item["type"] == type_]


def run_job(session_factory) -> int:
    with session_factory() as db:
        return rating_service.process_due(db, app_clock.now())


def listing_status(session_factory, listing_id: str) -> str:
    with session_factory() as db:
        return db.execute(
            text("SELECT status FROM listings WHERE id = :id"),
            {"id": listing_id.replace("-", "")},
        ).scalar_one()


def rated_activity(activity, ratee: str, stars: list[int], **extra) -> "Activity":
    """`ratee` organizatörü olduğu etkinlikte, her katılımcıdan sırayla `stars` puanlarını alır;
    pencere kapanır."""
    names = [f"P{index}{ratee}" for index in range(len(stars))]
    current = activity(organizer=ratee, participants=names, **extra)
    current.finalize()
    for name, value in zip(names, stars, strict=True):
        response = current.rate(name, ratee, value)
        assert response.status_code == 201, response.text
    current.close_window()
    return current
