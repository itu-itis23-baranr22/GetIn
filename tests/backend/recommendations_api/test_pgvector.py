"""The PostgreSQL path of the recommendations: one pgvector query (`<=>`, then start time, LIMIT).

Runs only with TEST_DATABASE_URL, a PostgreSQL database with the pgvector extension available
(e.g. the docker compose database). Each run works in its own new schema and drops it at the
end, so the data in the database is not touched:

    TEST_DATABASE_URL=postgresql+psycopg://getin:getin@localhost:5432/getin python -m pytest ...
"""

import os
import uuid

import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker

from app.models.base import Base
from app.models.category import Category, category_id_for
from app.models.embedding import CategoryEmbedding, ListingEmbedding
from app.models.listing import ListingStatus
from app.models.participation import JoinRequestStatus
from app.models.user import ExperienceLevel, User, UserInterest
from app.recommendations import DEFAULT_CATEGORIES
from app.services import recommendations

from .conftest import CATEGORY_KEYS, FAKE_MODEL, add_listing, add_request, axis

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "").strip()
pytestmark = pytest.mark.skipif(
    not TEST_DATABASE_URL.startswith("postgresql"),
    reason="set TEST_DATABASE_URL to a PostgreSQL database with pgvector",
)


@pytest.fixture
def pg(clock):
    """A session factory on a new schema of the test database (dropped afterwards).

    Every table name is translated to the new schema (schema_translate_map), so nothing is read
    from or written to the tables the database already has; `public` stays on the search path
    only for the `vector` type and operators of the extension.
    """
    schema = f"test_recommendations_{uuid.uuid4().hex[:8]}"
    admin = create_engine(TEST_DATABASE_URL)
    with admin.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = create_engine(
        TEST_DATABASE_URL, connect_args={"options": f"-csearch_path={schema},public"}
    ).execution_options(schema_translate_map={None: schema})
    try:
        yield _prepare(engine, clock), engine
    finally:
        engine.dispose()
        with admin.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


def _prepare(engine, clock) -> sessionmaker:
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as db:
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
        for key in CATEGORY_KEYS:
            db.add(
                CategoryEmbedding(
                    category_id=category_id_for(key),
                    embedding=axis(key),
                    model=FAKE_MODEL,
                    updated_at=clock.now(),
                )
            )
        db.commit()
    return factory


def person(factory, email: str, interests=()) -> uuid.UUID:
    user_id = uuid.uuid4()
    with factory() as db:
        db.add(
            User(id=user_id, email=email, password_hash="x" * 60, display_name=email.split("@")[0])
        )
        for key in interests:
            db.add(
                UserInterest(
                    user_id=user_id,
                    category_id=category_id_for(key),
                    experience_level=ExperienceLevel.BEGINNER,
                )
            )
        db.commit()
    return user_id


def ranking(factory, user_id, clock, use_pgvector: bool) -> tuple[str, list[uuid.UUID]]:
    with factory() as db:
        result = recommendations.recommend_for(
            db, db.get(User, user_id), clock.now(), use_pgvector=use_pgvector
        )
    return result.basis, [item.id for item in result.items]


def test_pgvector_query_gives_the_same_ranking_as_the_python_path(pg, clock):
    factory, engine = pg
    organizer = person(factory, "organizer@example.com")
    me = person(factory, "deniz@example.com", interests=["hiking", "board_games"])
    hiking = add_listing(factory, organizer, "hiking", days=1, embedding=axis("hiking"))
    board = add_listing(factory, organizer, "board_games", days=2, embedding=axis("board_games"))
    concert = add_listing(factory, organizer, "concert", days=4, embedding=axis("concert"))
    laser = add_listing(factory, organizer, "laser_tag", days=5, embedding=axis("laser_tag"))
    unscored = add_listing(factory, organizer, "hiking", days=3)
    add_listing(factory, organizer, "hiking", status=ListingStatus.FULL, embedding=axis("hiking"))
    joined = add_listing(factory, organizer, "laser_tag", days=3, embedding=axis("laser_tag"))
    add_request(factory, joined, me, JoinRequestStatus.APPROVED)

    statements: list[str] = []
    event.listen(engine, "before_cursor_execute", lambda *args: statements.append(args[2]))
    in_postgres = ranking(factory, me, clock, use_pgvector=True)
    in_python = ranking(factory, me, clock, use_pgvector=False)

    expected = [hiking, board, laser, concert, unscored]
    assert in_postgres == in_python == ("interests_and_history", expected)
    assert any("<=>" in statement and "LIMIT" in statement for statement in statements)


def test_vectors_of_another_model_count_as_missing_in_both_paths(pg, clock):
    """#90 review: only vectors of GEMINI_EMBEDDING_MODEL are compared; an old model's listing
    vector counts as missing (unscored) until the background job replaces it."""
    factory, _ = pg
    organizer = person(factory, "organizer@example.com")
    me = person(factory, "deniz@example.com", interests=["hiking"])
    scored = add_listing(factory, organizer, "hiking", days=2, embedding=axis("hiking"))
    old = add_listing(factory, organizer, "hiking", days=1, embedding=axis("hiking"))
    old_concert = add_listing(factory, organizer, "concert", days=1, embedding=axis("hiking"))
    with factory() as db:
        for listing_id in (old, old_concert):
            db.get(ListingEmbedding, listing_id).model = "old-model"
        db.commit()

    in_postgres = ranking(factory, me, clock, use_pgvector=True)
    in_python = ranking(factory, me, clock, use_pgvector=False)

    # The old hiking vector is not used: unscored, after the scored one. The concert with an
    # old vector has no score and is not an interest, so it is not recommended.
    assert in_postgres == in_python == ("interests", [scored, old])


def test_pgvector_path_applies_the_exclusions_in_sql(pg, clock):
    factory, _ = pg
    organizer = person(factory, "organizer@example.com")
    me = person(factory, "deniz@example.com", interests=["hiking"])
    kept = add_listing(factory, organizer, "hiking", days=1, embedding=axis("hiking"))
    add_listing(factory, me, "hiking", days=1, embedding=axis("hiking"))  # own
    requested = add_listing(factory, organizer, "hiking", days=1, embedding=axis("hiking"))
    add_request(factory, requested, me, JoinRequestStatus.PENDING)
    add_listing(factory, organizer, "hiking", days=-1, embedding=axis("hiking"))  # started
    for n in range(12):
        add_listing(factory, organizer, "concert", days=2 + n, embedding=axis("concert"))

    basis, items = ranking(factory, me, clock, use_pgvector=True)

    assert basis == "interests"
    assert items[0] == kept
    assert len(items) == 10
    assert requested not in items
