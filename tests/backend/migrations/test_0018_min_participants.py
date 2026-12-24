"""Migration 0018 (minimum number of participants, #171) on SQLite.

Uses the database fixture of test_0009_profiles.py (SQLite foreign keys enabled). The CHECK
constraints are only changed on PostgreSQL; that path was run by hand against a throwaway
PostgreSQL 16 container (alembic upgrade head / check / downgrade -1 / upgrade head).
"""

import sqlalchemy as sa
from alembic.script import ScriptDirectory

from alembic import command

from .test_0009_profiles import database, foreign_key_problems  # noqa: F401


def listing_columns(engine) -> dict[str, dict]:
    return {column["name"]: column for column in sa.inspect(engine).get_columns("listings")}


def test_0018_is_the_single_head(database):  # noqa: F811
    config, _ = database
    script = ScriptDirectory.from_config(config)

    # 0019 (#170) follows it; the head is checked in test_0019_moderator_board_access.py.
    assert (
        script.get_revision("0019_moderator_board_access").down_revision == "0018_min_participants"
    )
    assert script.get_revision("0018_min_participants").down_revision == "0017_more_categories"


def test_upgrade_adds_the_columns_and_downgrade_removes_them(database):  # noqa: F811
    config, engine = database

    command.upgrade(config, "head")
    columns = listing_columns(engine)
    assert columns["min_participants"]["nullable"] is True
    assert columns["cancelled_by_system"]["nullable"] is False

    command.downgrade(config, "0017_more_categories")
    assert {"min_participants", "cancelled_by_system"}.isdisjoint(listing_columns(engine))

    command.upgrade(config, "head")
    assert {"min_participants", "cancelled_by_system"} <= set(listing_columns(engine))
    assert foreign_key_problems(engine) == []
