"""GET /categories: the predefined activity categories (FR-04)."""

import uuid

from app.models.category import category_id
from app.recommendations.default_categories import DEFAULT_CATEGORIES

from .conftest import API


def test_categories_are_listed_without_sign_in(client):
    response = client.get(f"{API}/categories")

    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert len(items) == len(DEFAULT_CATEGORIES) == 10
    # Contract schema Category: id, name, description; the slug is internal.
    assert all(set(item) == {"id", "name", "description"} for item in items)
    hiking = next(item for item in items if item["name"] == "Hiking")
    assert hiking == {
        "id": str(category_id("hiking")),
        "name": "Hiking",
        "description": "walking on nature trails, in forests and mountains",
    }


def test_categories_are_sorted_by_name(client):
    names = [item["name"] for item in client.get(f"{API}/categories").json()["items"]]

    assert names == sorted(names)


def test_category_ids_are_the_same_in_every_environment():
    # uuid5 of the slug with a fixed namespace: a seeded database, the tests and the clients
    # agree on the ids. If this value changes, every stored interest points to a wrong id.
    assert category_id("hiking") == uuid.UUID("846c0eb3-baae-5cf6-8062-7e3df8e1ee7a")
