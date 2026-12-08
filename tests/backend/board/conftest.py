"""Mesaj panosu testleri (#45). Katılım testlerinin fixture'larını kullanır."""

from ..participation import conftest as participation_fixtures
from ..participation.conftest import API, LISTINGS, act, assert_problem, joined, new_listing

client = participation_fixtures.client
clock = participation_fixtures.clock
session_factory = participation_fixtures.session_factory
seed_categories = participation_fixtures.seed_categories
keyword_moderation = participation_fixtures.keyword_moderation
people = participation_fixtures.people

__all__ = ["API", "LISTINGS", "act", "assert_problem", "joined", "new_listing"]


def board(listing_id: str) -> str:
    return f"{LISTINGS}/{listing_id}/messages"


def post(client, headers, listing_id, body):
    return client.post(board(listing_id), json={"body": body}, headers=headers)


def posted(client, headers, listing_id, body) -> dict:
    response = post(client, headers, listing_id, body)
    assert response.status_code == 201, response.text
    return response.json()


def read(client, headers, listing_id, **params) -> dict:
    response = client.get(board(listing_id), params=params, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def bodies(page: dict) -> list[str | None]:
    return [m["body"] for m in page["items"]]
