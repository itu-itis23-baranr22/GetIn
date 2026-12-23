"""Migration 0019 (`view_board` in the moderator audit log, #170) on SQLite.

Uses the database fixture of test_0009_profiles.py (SQLite foreign keys enabled). The same
round trip was run on PostgreSQL by hand (alembic upgrade head / check / downgrade -1 /
upgrade head). 0019 follows 0018_min_participants (#175).
"""

import importlib.util
import uuid
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.script import ScriptDirectory
from sqlalchemy.exc import IntegrityError

from alembic import command
from app.models.moderation import AUDIT_ACTIONS

from .test_0009_profiles import add_user, database, foreign_key_problems  # noqa: F401

PREVIOUS = "0018_min_participants"
MIGRATION_PATH = (
    Path(__file__).resolve().parents[3] / "backend" / "alembic" / "versions"
    / "0019_moderator_board_access.py"
)  # fmt: skip


def _load_migration():
    spec = importlib.util.spec_from_file_location("migration_0019", MIGRATION_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def add_action(engine, moderator_id: str, action: str) -> None:
    with engine.begin() as connection:
        connection.execute(
            sa.text(
                "INSERT INTO moderator_actions "
                "(id, moderator_id, action, target_type, target_id, reason, created_at) "
                "VALUES (:id, :moderator, :action, 'listing', :target, 'case x', CURRENT_TIMESTAMP)"
            ),
            {
                "id": uuid.uuid4().hex,
                "moderator": moderator_id,
                "action": action,
                "target": uuid.uuid4().hex,
            },
        )


def count(engine) -> int:
    with engine.connect() as connection:
        return connection.execute(sa.text("SELECT COUNT(*) FROM moderator_actions")).scalar_one()


def test_0019_is_the_single_head(database):  # noqa: F811
    config, _ = database
    script = ScriptDirectory.from_config(config)

    # 0020 (#167) follows it; the head is checked in test_0020_user_photos.py.
    assert script.get_revision("0020_user_photos").down_revision == "0019_moderator_board_access"
    assert script.get_revision("0019_moderator_board_access").down_revision == PREVIOUS


def test_0019_action_lists_match_the_model():
    migration = _load_migration()

    assert migration.NEW_ACTIONS == AUDIT_ACTIONS
    assert set(migration.NEW_ACTIONS) - set(migration.OLD_ACTIONS) == {"view_board"}


def test_upgrade_allows_view_board_and_keeps_rows(database):  # noqa: F811
    config, engine = database
    command.upgrade(config, PREVIOUS)
    with engine.begin() as connection:
        moderator = add_user(connection)
    add_action(engine, moderator, "remove")
    with pytest.raises(IntegrityError):
        add_action(engine, moderator, "view_board")

    command.upgrade(config, "head")

    add_action(engine, moderator, "view_board")
    assert count(engine) == 2
    with pytest.raises(IntegrityError):
        add_action(engine, moderator, "not_an_action")
    indexes = {i["name"] for i in sa.inspect(engine).get_indexes("moderator_actions")}
    assert "ix_moderator_actions_created_at" in indexes
    foreign_keys = {f["name"] for f in sa.inspect(engine).get_foreign_keys("moderator_actions")}
    assert foreign_keys == {"fk_moderator_actions_moderator_id"}
    assert foreign_key_problems(engine) == []


def test_downgrade_and_upgrade_again(database):  # noqa: F811
    config, engine = database
    command.upgrade(config, "head")
    with engine.begin() as connection:
        moderator = add_user(connection)
    add_action(engine, moderator, "restore")

    command.downgrade(config, PREVIOUS)
    assert count(engine) == 1
    with pytest.raises(IntegrityError):
        add_action(engine, moderator, "view_board")

    command.upgrade(config, "head")
    add_action(engine, moderator, "view_board")
    assert count(engine) == 2


def test_downgrade_stops_while_view_board_records_exist(database):  # noqa: F811
    config, engine = database
    command.upgrade(config, "head")
    with engine.begin() as connection:
        moderator = add_user(connection)
    add_action(engine, moderator, "view_board")

    with pytest.raises(RuntimeError, match="view_board"):
        command.downgrade(config, PREVIOUS)

    assert count(engine) == 1  # the audit record is kept
    with engine.connect() as connection:
        version = connection.execute(sa.text("SELECT version_num FROM alembic_version"))
        assert version.scalar_one() == "0019_moderator_board_access"
