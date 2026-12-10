"""NUL characters on PostgreSQL: the requests of test_nul_characters_api.py (#88, bodies) and
test_nul_parameters_api.py (#109, path and query parameters).

PostgreSQL text cannot contain NUL; psycopg refuses such a value ("PostgreSQL text fields cannot
contain NUL (0x00) bytes"), so before #88 and #109 these requests failed at the database and the
API answered 500. These tests run only
when TEST_DATABASE_URL points to a PostgreSQL database (e.g.
postgresql+psycopg://getin:getin@localhost:5432/getin); each test creates a schema of its own
there and drops it afterwards.
"""

import os
import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401  (tabloların metadata'ya kaydolması için)
from app.models.base import Base
from app.models.embedding import CategoryEmbedding, ListingEmbedding

from ..moderation_panel import conftest as panel_fixtures
from ..participation import conftest as participation_fixtures
from .conftest import (
    CLUBS,
    ENCODINGS,
    LISTINGS,
    NUL_PARAMETER_REQUESTS,
    NUL_REQUESTS,
    QUEUE,
    assert_nul_refused,
    nul_in_every_get_route,
)

# App, clock, categories and keyword moderation (autouse), users, a moderator; the database is
# below.
client = participation_fixtures.client
clock = participation_fixtures.clock
seed_categories = participation_fixtures.seed_categories
keyword_moderation = participation_fixtures.keyword_moderation
people = participation_fixtures.people
moderator = panel_fixtures.moderator

DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="TEST_DATABASE_URL is not set")


@pytest.fixture
def session_factory():
    """Replaces the SQLite database of the API fixtures with a new schema in TEST_DATABASE_URL."""
    admin = create_engine(DATABASE_URL)
    if admin.dialect.name != "postgresql":
        admin.dispose()
        pytest.skip("TEST_DATABASE_URL is not a PostgreSQL database")
    schema = f"test_nul_{uuid.uuid4().hex[:12]}"
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = create_engine(DATABASE_URL, connect_args={"options": f"-c search_path={schema}"})
    try:
        # The embedding tables (#35) need the pgvector type, which is not on this search_path;
        # these requests do not use them.
        skipped = {ListingEmbedding.__table__, CategoryEmbedding.__table__}
        Base.metadata.create_all(
            engine, tables=[table for table in Base.metadata.sorted_tables if table not in skipped]
        )
        yield sessionmaker(bind=engine, expire_on_commit=False)
    finally:
        engine.dispose()
        with admin.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


@pytest.mark.parametrize(("send", "field"), NUL_REQUESTS)
def test_text_with_nul_is_refused_before_it_reaches_postgresql(client, people, send, field):
    assert_nul_refused(send(client, people), field)


@pytest.mark.parametrize(("send", "field"), NUL_PARAMETER_REQUESTS)
def test_parameter_with_nul_is_refused_before_it_reaches_postgresql(
    client, people, moderator, send, field
):
    assert_nul_refused(send(client, people, moderator), field)


def test_nul_in_a_query_parameter_of_every_get_route_is_not_a_500(client, moderator):
    assert nul_in_every_get_route(client, moderator) == []


def test_query_values_without_nul_reach_postgresql_unchanged(client, moderator):
    """No other encoding becomes a NUL on the way: PostgreSQL accepts every value."""
    for value in [param.values[0] for param in ENCODINGS]:
        for url in (f"{CLUBS}?q={value}", f"{LISTINGS}?q={value}", f"{QUEUE}?kind={value}"):
            response = client.get(url, headers=moderator)
            assert response.status_code == 200, f"{url}: {response.text}"
