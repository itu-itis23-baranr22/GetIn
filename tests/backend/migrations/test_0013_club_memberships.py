"""Migration 0013 (club membership requests and the listings.club_id index, #40) on SQLite.

Uses the database fixture of test_0009_profiles.py: migrations run with SQLite's foreign key
checks switched on. The foreign key of listings.club_id exists only on PostgreSQL (see the
migration); tests/backend/clubs/test_club_locks_postgres.py checks it there.
"""

import uuid

import pytest
import sqlalchemy as sa
from alembic.script import ScriptDirectory
from sqlalchemy.exc import IntegrityError

from alembic import command

from .test_0009_profiles import add_user, database, foreign_key_problems, tables  # noqa: F401

TABLE = "club_membership_requests"


def add_club(connection) -> str:
    university_id, club_id = uuid.uuid4().hex, uuid.uuid4().hex
    connection.execute(
        sa.text("INSERT INTO universities (id, name) VALUES (:id, :name)"),
        {"id": university_id, "name": f"Test {university_id}"},
    )
    connection.execute(
        sa.text(
            "INSERT INTO clubs (id, name, name_key, university_id, description, status, "
            "created_at, updated_at) VALUES (:id, 'Kulüp', 'kulup', :university_id, 'x', "
            "'active', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        ),
        {"id": club_id, "university_id": university_id},
    )
    return club_id


def add_request(connection, club_id: str, user_id: str, status: str = "pending") -> None:
    connection.execute(
        sa.text(
            f"INSERT INTO {TABLE} (id, club_id, user_id, status, created_at) "
            "VALUES (:id, :club_id, :user_id, :status, CURRENT_TIMESTAMP)"
        ),
        {"id": uuid.uuid4().hex, "club_id": club_id, "user_id": user_id, "status": status},
    )


def test_0013_is_part_of_a_single_chain(database):  # noqa: F811
    config, _ = database
    script = ScriptDirectory.from_config(config)

    assert len(script.get_heads()) == 1
    down = script.get_revision("0013_club_memberships").down_revision
    assert down == "0012_recommendation_embeddings"
    # One linear chain 0001, 0002, ... without gaps or branches.
    numbers = [revision.revision[:4] for revision in script.walk_revisions()]
    assert numbers == [f"{number:04}" for number in range(len(numbers), 0, -1)]


def test_one_pending_request_per_user_and_club(database):  # noqa: F811
    config, engine = database
    command.upgrade(config, "head")
    with engine.begin() as connection:
        user_id, club_id = add_user(connection), add_club(connection)
        # Decided requests stay next to a new pending one.
        add_request(connection, club_id, user_id, "rejected")
        add_request(connection, club_id, user_id, "accepted")
        add_request(connection, club_id, user_id)
    assert foreign_key_problems(engine) == []

    for bad in (
        (club_id, user_id, "pending"),  # second pending request
        (club_id, user_id, "maybe"),  # unknown status
        (club_id, uuid.uuid4().hex, "pending"),  # unknown user
        (uuid.uuid4().hex, user_id, "pending"),  # unknown club
    ):
        with pytest.raises(IntegrityError), engine.begin() as connection:
            add_request(connection, *bad)


def test_downgrade_removes_only_0013(database):  # noqa: F811
    config, engine = database
    command.upgrade(config, "head")
    with engine.begin() as connection:
        user_id, club_id = add_user(connection), add_club(connection)
        add_request(connection, club_id, user_id)

    command.downgrade(config, "0012_recommendation_embeddings")

    assert TABLE not in tables(engine)
    assert {"clubs", "club_members", "listings", "listing_parse_requests"} <= tables(engine)
    indexes = {index["name"] for index in sa.inspect(engine).get_indexes("listings")}
    assert "ix_listings_club_id_start_time" not in indexes
    with engine.connect() as connection:
        assert connection.execute(sa.text("SELECT id FROM clubs")).scalars().all() == [club_id]

    command.upgrade(config, "head")
    assert TABLE in tables(engine)
