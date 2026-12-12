"""Migration 0011 (daily count of descriptions for the listing form, #48, NFR-15.2) on SQLite.

Uses the database fixture of test_0009_profiles.py: migrations run with SQLite's foreign key
checks switched on.
"""

import uuid

import pytest
import sqlalchemy as sa
from alembic.script import ScriptDirectory
from sqlalchemy.exc import IntegrityError

from alembic import command

from .test_0009_profiles import add_user, database, foreign_key_problems, tables  # noqa: F401


def test_0011_is_part_of_a_single_chain(database):  # noqa: F811
    config, _ = database
    script = ScriptDirectory.from_config(config)

    assert len(script.get_heads()) == 1
    assert (
        script.get_revision("0011_listing_parse_requests").down_revision
        == "0010_notification_actor"
    )
    # One linear chain 0001, 0002, ... without gaps or branches.
    numbers = [revision.revision[:4] for revision in script.walk_revisions()]
    assert numbers == [f"{number:04}" for number in range(len(numbers), 0, -1)]


def test_table_and_rules(database):  # noqa: F811
    config, engine = database
    command.upgrade(config, "head")
    assert "listing_parse_requests" in tables(engine)
    indexes = sa.inspect(engine).get_indexes("listing_parse_requests")
    assert [index["column_names"] for index in indexes] == [["user_id", "created_at"]]

    with engine.begin() as connection:
        user_id = add_user(connection)
        connection.execute(
            sa.text(
                "INSERT INTO listing_parse_requests (id, user_id, created_at) "
                "VALUES (:id, :user_id, CURRENT_TIMESTAMP)"
            ),
            {"id": uuid.uuid4().hex, "user_id": user_id},
        )
    assert foreign_key_problems(engine) == []

    # FK: only existing users.
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            sa.text(
                "INSERT INTO listing_parse_requests (id, user_id, created_at) "
                "VALUES (:id, :user_id, CURRENT_TIMESTAMP)"
            ),
            {"id": uuid.uuid4().hex, "user_id": uuid.uuid4().hex},
        )


def test_downgrade_removes_only_0011(database):  # noqa: F811
    config, engine = database
    command.upgrade(config, "head")
    with engine.begin() as connection:
        user_id = add_user(connection)

    command.downgrade(config, "0010_notification_actor")

    assert "listing_parse_requests" not in tables(engine)
    assert {"user_interests", "listings", "notifications"} <= tables(engine)
    # 0010 stays.
    columns = {column["name"] for column in sa.inspect(engine).get_columns("notifications")}
    assert "actor_id" in columns
    with engine.connect() as connection:
        assert connection.execute(sa.text("SELECT id FROM users")).scalars().all() == [user_id]

    command.upgrade(config, "head")
    assert "listing_parse_requests" in tables(engine)
