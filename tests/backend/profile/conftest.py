"""Profile tests (#25): the auth test app and database (#24), with the categories added and
the moderation service replaced so that no test reaches the AI service."""

import pytest

from app.api.deps import get_moderation_service
from app.models.category import Category, category_id_for
from app.moderation import (
    InMemoryKeywordStore,
    InMemoryModerationQueue,
    ModerationCategory,
    ModerationService,
)
from app.recommendations.default_categories import DEFAULT_CATEGORIES

from ..auth.conftest import (  # noqa: F401  (client and session_factory are pytest fixtures)
    API,
    assert_problem,
    auth_header,
    client,
    register,
    session_factory,
)
from ..moderation.conftest import FakeClassifier

# A bio that the fake classifier flags (see `moderation` below).
FLAGGED_BIO = "Bedava bahis kuponları için DM at"


def category_ids() -> dict[str, str]:
    """Category id by key, as the API returns it."""
    return {
        category.category_id: str(category_id_for(category.category_id))
        for category in DEFAULT_CATEGORIES
    }


@pytest.fixture(autouse=True)
def categories(session_factory):  # noqa: F811
    """The tests create the tables without Alembic, so the categories of migration 0002_listings
    are added here."""
    with session_factory() as db:
        for category in DEFAULT_CATEGORIES:
            db.add(
                Category(
                    id=category_id_for(category.category_id),
                    key=category.category_id,
                    name=category.name,
                    description=category.description,
                )
            )
        db.commit()
    return category_ids()


class Moderation:
    """The real moderation service with a fake AI classifier and an inspectable queue."""

    def __init__(self) -> None:
        self.classifier = FakeClassifier({FLAGGED_BIO: ModerationCategory.SPAM})
        self.queue = InMemoryModerationQueue()
        self.service = ModerationService(self.classifier, InMemoryKeywordStore([]), self.queue)


@pytest.fixture(autouse=True)
def moderation(client):  # noqa: F811
    fake = Moderation()
    client.app.dependency_overrides[get_moderation_service] = lambda: fake.service
    return fake


def signed_in(api, **overrides) -> dict[str, str]:
    """Registers a user and returns the Authorization header of the new session."""
    response = register(api, **overrides)
    assert response.status_code == 201, response.text
    return auth_header(response.json()["accessToken"])


def patch_me(api, headers, body):
    return api.patch(f"{API}/users/me", json=body, headers=headers)


def get_me(api, headers):
    response = api.get(f"{API}/users/me", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def field_errors(body: dict) -> dict[str, str]:
    return {error["field"]: error["message"] for error in body["errors"]}


__all__ = [
    "API",
    "FLAGGED_BIO",
    "assert_problem",
    "category_ids",
    "field_errors",
    "get_me",
    "patch_me",
    "signed_in",
]
