"""PostgreSQL integration tests for pending moderation rechecks (#112).

Verifies the PostgreSQL-specific upsert path (`ON CONFLICT DO NOTHING` in
`DbPendingModerationStore`), editing/rechecking listings, messages and bios, and `QueueItem.source`
on real PostgreSQL. Skipped unless `TEST_DATABASE_URL` points to PostgreSQL.
"""

import os
import uuid

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.api.deps import get_text_classifier
from app.models.base import Base
from app.models.embedding import CategoryEmbedding, ListingEmbedding
from app.models.moderation import PendingModerationCheck
from app.moderation import ModerationCategory
from app.services import moderation_recheck

from .conftest import API, LISTINGS, joined, new_listing, posted, queue
from .test_moderation_recheck import (
    HIDDEN_HARM_BIO,
    HIDDEN_HARM_LISTING,
    HIDDEN_HARM_MESSAGE,
    ToggleClassifier,
)

DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="TEST_DATABASE_URL is not set")


@pytest.fixture
def postgres():
    admin = create_engine(DATABASE_URL)
    if admin.dialect.name != "postgresql":
        admin.dispose()
        pytest.skip("TEST_DATABASE_URL is not a PostgreSQL database")
    schema = f"test_mod_recheck_{uuid.uuid4().hex[:12]}"
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = create_engine(
        DATABASE_URL,
        connect_args={"options": f"-c search_path={schema} -c lock_timeout=10s"},
    )
    try:
        skipped = {ListingEmbedding.__table__, CategoryEmbedding.__table__}
        Base.metadata.create_all(
            engine, tables=[table for table in Base.metadata.sorted_tables if table not in skipped]
        )
        yield engine
    finally:
        engine.dispose()
        with admin.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


@pytest.fixture
def session_factory(postgres):
    return sessionmaker(bind=postgres, expire_on_commit=False)


def test_postgres_pending_upsert_recheck_and_sources(
    client, people, moderator, session_factory, clock
):
    clf = ToggleClassifier(
        {
            HIDDEN_HARM_LISTING: ModerationCategory.HARASSMENT_OR_HATE,
            HIDDEN_HARM_MESSAGE: ModerationCategory.HARASSMENT_OR_HATE,
            HIDDEN_HARM_BIO: ModerationCategory.SEXUAL,
        },
        unavailable=True,
        status=503,
    )
    client.app.dependency_overrides[get_text_classifier] = lambda: clf

    organizer = people.add("Ece")
    member = people.add("Ali")
    listing = new_listing(client, organizer, joinMode="open", description="İlk metin")
    # Second edit while unavailable exercises PostgreSQL ON CONFLICT DO NOTHING (single row).
    assert (
        client.patch(
            f"{LISTINGS}/{listing['id']}",
            json={"description": HIDDEN_HARM_LISTING},
            headers=organizer,
        ).status_code
        == 200
    )
    joined(client, member, listing["id"])
    message = posted(client, member, listing["id"], HIDDEN_HARM_MESSAGE)
    assert (
        client.patch(f"{API}/users/me", json={"bio": HIDDEN_HARM_BIO}, headers=member).status_code
        == 200
    )

    with session_factory() as db:
        rows = db.scalars(select(PendingModerationCheck)).all()
    assert len(rows) == 3

    clf.unavailable = False
    clock.advance(minutes=1)
    with session_factory() as db:
        checked = moderation_recheck.recheck_pending(db, clf, clock.now())
    assert checked == 3

    with session_factory() as db:
        assert db.scalars(select(PendingModerationCheck)).all() == []

    items = {item["subject"]["id"]: item for item in queue(client, moderator)}
    assert items[listing["id"]]["source"] == "gemini_recheck"
    assert items[message["id"]]["source"] == "gemini_recheck"
    member_id = client.get(f"{API}/users/me", headers=member).json()["id"]
    assert items[member_id]["source"] == "gemini_recheck"
