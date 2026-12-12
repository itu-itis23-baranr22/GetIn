from datetime import UTC, datetime, timedelta

import pytest

from app.core.config import Settings
from app.recommendations import (
    EmbeddingUnavailable,
    ListingCandidate,
    RecommendationService,
    UserContext,
)

NOW = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)

# Toy 3-dimensional "embedding space": one axis per category.
CATEGORY_VECTORS = {
    "hiking": [1.0, 0.0, 0.0],
    "board_games": [0.0, 1.0, 0.0],
    "laser_tag": [0.0, 0.0, 1.0],
}


def make_settings(**values) -> Settings:
    """Settings from `values` and the environment variables; a local .env file is not read."""
    return Settings(_env_file=None, **values)


def listing(listing_id, category="hiking", embedding=None, days=2, **kw):
    defaults = dict(
        organizer_id="org",
        title=f"Listing {listing_id}",
        description="",
        start_time=NOW + timedelta(days=days),
        capacity=6,
    )
    defaults.update(kw)
    return ListingCandidate(
        listing_id=listing_id, category_id=category, embedding=embedding, **defaults
    )


def user(**kw):
    kw.setdefault("interest_category_ids", frozenset({"hiking"}))
    return UserContext(user_id="me", **kw)


@pytest.fixture
def service():
    return RecommendationService(CATEGORY_VECTORS)


class FakeEmbedder:
    """Stands in for the Gemini embedding API: maps keywords in the text to the toy axes."""

    dimensions = 3

    def __init__(self, unavailable=False):
        self.unavailable = unavailable
        self.calls: list[list[str]] = []

    def embed(self, texts):
        self.calls.append(list(texts))
        if self.unavailable:
            raise EmbeddingUnavailable("service down")
        out = []
        for t in texts:
            t = t.lower()
            v = [
                float("hik" in t or "yürüyüş" in t),
                float("board" in t or "kutu" in t),
                float("laser" in t),
            ]
            out.append(v if any(v) else [0.1, 0.1, 0.1])
        return out
