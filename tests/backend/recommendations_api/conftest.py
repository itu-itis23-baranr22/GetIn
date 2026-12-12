"""GET /recommendations and the embedding job (#35, US-26).

The listing tests' app, database, clock and categories are used. Listings, participations and
embeddings are written straight to the database, so that every case (full, club-only, under
review, ...) can be set up directly. Vectors live in a toy space: one axis per category, padded
to the stored size of 768. No test reaches the AI service.
"""

import uuid
from datetime import timedelta

import pytest

from app.core.config import get_settings
from app.models.category import category_id_for
from app.models.embedding import EMBEDDING_DIMENSIONS, CategoryEmbedding, ListingEmbedding
from app.models.listing import (
    Audience,
    CostType,
    Difficulty,
    JoinMode,
    Listing,
    ListingStatus,
    ModerationStatus,
)
from app.models.participation import JoinRequest, JoinRequestStatus
from app.recommendations import DEFAULT_CATEGORIES, EmbeddingUnavailable
from app.services.geo import resolve_public_area

from ..auth.conftest import API, PASSWORD
from ..listings.conftest import (  # noqa: F401  (client, clock, ... are pytest fixtures)
    BELGRAD,
    assert_problem,
    client,
    clock,
    keyword_moderation,
    seed_categories,
    session_factory,
    sign_up,
)

RECOMMENDATIONS = f"{API}/recommendations"
CATEGORY_KEYS = [category.category_id for category in DEFAULT_CATEGORIES]
FAKE_MODEL = "fake-embedding"


def vector(*weights: tuple[str, float]) -> list[float]:
    """A vector in the toy space: weight per category axis, e.g. vector(("hiking", 1))."""
    values = [0.0] * EMBEDDING_DIMENSIONS
    for key, weight in weights:
        values[CATEGORY_KEYS.index(key)] += weight
    return values


def axis(key: str) -> list[float]:
    return vector((key, 1.0))


@pytest.fixture(autouse=True)
def frozen_clock(clock):  # noqa: F811
    """The auth tests' FakeClock in every test: 2026-11-20 09:00 UTC."""
    return clock


@pytest.fixture(autouse=True)
def embedding_model_setting(monkeypatch):
    """The settings' model is the fake embedder's model: recommendations use only vectors of
    GEMINI_EMBEDDING_MODEL, and the tests store theirs with FAKE_MODEL."""
    monkeypatch.setenv("GEMINI_EMBEDDING_MODEL", FAKE_MODEL)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def user(client, email: str, interests=(), name: str = "Deniz Yılmaz"):  # noqa: F811
    """Signs up a user with `interests` (category keys); returns (headers, user id)."""
    headers = sign_up(client, email, name)
    if interests:
        body = {
            "interests": [
                {"categoryId": str(category_id_for(key)), "experienceLevel": "beginner"}
                for key in interests
            ]
        }
        assert client.patch(f"{API}/users/me", json=body, headers=headers).status_code == 200
    me = client.get(f"{API}/users/me", headers=headers).json()
    return headers, uuid.UUID(me["id"])


@pytest.fixture
def organizer_id(client):  # noqa: F811
    return user(client, "organizer@example.com", name="Ece Organizatör")[1]


def add_listing(
    session_factory,  # noqa: F811
    organizer_id: uuid.UUID,
    category: str = "hiking",
    *,
    days: float = 2,
    embedding: list[float] | None = None,
    title: str | None = None,
    **fields,
) -> uuid.UUID:
    """A listing straight in the database (open, visible, for everyone unless overridden)."""
    from app.core import clock as app_clock

    now = app_clock.now()
    area = resolve_public_area(BELGRAD["lat"], BELGRAD["lng"])
    listing_id = uuid.uuid4()
    values = {
        "id": listing_id,
        "organizer_id": organizer_id,
        "category_id": category_id_for(category),
        "title": title or f"{category} activity",
        "description": "Kolay tempolu bir etkinlik.",
        "start_time": now + timedelta(days=days),
        "duration_minutes": 120,
        "capacity": 8,
        "difficulty": Difficulty.BEGINNER,
        "location_lat": BELGRAD["lat"],
        "location_lng": BELGRAD["lng"],
        "location_address": BELGRAD["address"],
        "area_district": area.district,
        "area_city": area.city,
        "area_center_lat": area.center_lat,
        "area_center_lng": area.center_lng,
        "cost_type": CostType.FREE,
        "cost_amount": None,
        "join_mode": JoinMode.APPROVAL_REQUIRED,
        "audience": Audience.EVERYONE,
        "status": ListingStatus.OPEN,
        "moderation_status": ModerationStatus.VISIBLE,
        "created_at": now,
        "updated_at": now,
    }
    values.update(fields)
    with session_factory() as db:
        db.add(Listing(**values))
        db.flush()  # no ORM relationship orders the two inserts
        if embedding is not None:
            db.add(
                ListingEmbedding(
                    listing_id=listing_id,
                    embedding=embedding,
                    model=FAKE_MODEL,
                    text_hash="0" * 64,
                    updated_at=now,
                )
            )
        db.commit()
    return listing_id


def add_request(session_factory, listing_id, user_id, status=JoinRequestStatus.APPROVED):  # noqa: F811
    from app.core import clock as app_clock

    now = app_clock.now()
    with session_factory() as db:
        db.add(
            JoinRequest(
                id=uuid.uuid4(),
                listing_id=listing_id,
                applicant_id=user_id,
                status=status,
                requested_at=now,
                approved_at=now if status is JoinRequestStatus.APPROVED else None,
                offered_at=now if status is JoinRequestStatus.OFFERED else None,
                offer_expires_at=(
                    now + timedelta(hours=2) if status is JoinRequestStatus.OFFERED else None
                ),
                created_at=now,
            )
        )
        db.commit()


@pytest.fixture
def category_vectors(session_factory):  # noqa: F811
    """Category embeddings as the embedding job would store them: one axis per category."""
    from app.core import clock as app_clock

    with session_factory() as db:
        for key in CATEGORY_KEYS:
            db.add(
                CategoryEmbedding(
                    category_id=category_id_for(key),
                    embedding=axis(key),
                    model=FAKE_MODEL,
                    updated_at=app_clock.now(),
                )
            )
        db.commit()


def recommend(client, headers) -> dict:  # noqa: F811
    response = client.get(RECOMMENDATIONS, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def ids(body: dict) -> list[uuid.UUID]:
    return [uuid.UUID(item["id"]) for item in body["items"]]


class FakeEmbedder:
    """Stands in for the Gemini embedding API: the category name in the text picks the axis."""

    dimensions = EMBEDDING_DIMENSIONS
    model = FAKE_MODEL

    def __init__(self) -> None:
        self.unavailable = False
        self.status: int | None = None  # HTTP status of the failure, e.g. 429 (quota)
        self.calls: list[list[str]] = []

    def embed(self, texts):
        self.calls.append(list(texts))
        if self.unavailable:
            raise EmbeddingUnavailable("service down", status=self.status)
        vectors = []
        for text in texts:
            hit = next(
                (c.category_id for c in DEFAULT_CATEGORIES if c.name.lower() in text.lower()),
                CATEGORY_KEYS[0],
            )
            vectors.append(axis(hit))
        return vectors


__all__ = [
    "API",
    "CATEGORY_KEYS",
    "FAKE_MODEL",
    "PASSWORD",
    "RECOMMENDATIONS",
    "FakeEmbedder",
    "add_listing",
    "add_request",
    "assert_problem",
    "axis",
    "ids",
    "recommend",
    "user",
    "vector",
]
