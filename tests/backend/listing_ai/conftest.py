"""Listing form from a description (#48, US-27).

The listing tests' app, database, clock and categories are used. The AI extractor is replaced by
FakeExtractor, so no test reaches the AI service; the real model is checked with
backend/scripts/eval_listing_extraction.py and tests/backend/listing_ai/samples.json.
"""

import pytest
from sqlalchemy import text

from app.api.deps import get_listing_extractor
from app.listing_ai import ExtractionUnavailable

from ..listings.conftest import (  # noqa: F401  (client, clock, ... are pytest fixtures)
    LISTINGS,
    assert_problem,
    client,
    clock,
    created,
    keyword_moderation,
    listing_body,
    listing_count,
    organizer,
    other_user,
    seed_categories,
    session_factory,
    sign_up,
)

PARSE = f"{LISTINGS}/parse-description"

# Every key of the model's answer (app/listing_ai/prompt.py, RESPONSE_SCHEMA), all unstated.
EMPTY_ANSWER = {
    "title": None,
    "category": None,
    "date": None,
    "time": None,
    "duration_minutes": None,
    "location": None,
    "capacity": None,
    "difficulty": None,
    "is_free": None,
    "amount_per_person": None,
    "currency": None,
}


class FakeExtractor:
    """Answers like the model would: `answer` (missing keys are null), or fails."""

    def __init__(self) -> None:
        self.answer: dict = {}
        self.unavailable = False
        self.calls: list[dict] = []

    def extract(self, text, *, today, categories):
        self.calls.append({"text": text, "today": today, "categories": [c.key for c in categories]})
        if self.unavailable:
            raise ExtractionUnavailable("service down")
        return {**EMPTY_ANSWER, **self.answer}


@pytest.fixture(autouse=True)
def frozen_clock(clock):  # noqa: F811
    """The auth tests' FakeClock: Friday 2026-11-20, 09:00 UTC = 12:00 in Istanbul."""
    return clock


@pytest.fixture(autouse=True)
def extractor(client):  # noqa: F811
    fake = FakeExtractor()
    client.app.dependency_overrides[get_listing_extractor] = lambda: fake
    return fake


def parse(api, headers, description: str):
    return api.post(PARSE, json={"text": description}, headers=headers)


def parse_request_count(session_factory) -> int:  # noqa: F811
    with session_factory() as db:
        return db.execute(text("SELECT COUNT(*) FROM listing_parse_requests")).scalar_one()


__all__ = [
    "EMPTY_ANSWER",
    "PARSE",
    "assert_problem",
    "created",
    "listing_body",
    "listing_count",
    "parse",
    "parse_request_count",
    "sign_up",
]
