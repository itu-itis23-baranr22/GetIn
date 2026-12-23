"""Migration 0017 (more predefined categories, #56) on SQLite.

Uses the database fixture of test_0009_profiles.py (SQLite foreign keys enabled). The same
round trip was run on PostgreSQL by hand (alembic upgrade head / check / downgrade -1 / upgrade).
"""

import importlib.util
import uuid
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.script import ScriptDirectory

from alembic import command
from app.models.category import category_id_for
from app.recommendations import DEFAULT_CATEGORIES

from .test_0009_profiles import database, foreign_key_problems  # noqa: F401

MIGRATION_PATH = (
    Path(__file__).resolve().parents[3] / "backend" / "alembic" / "versions"
    / "0017_more_categories.py"
)  # fmt: skip
NEW_KEYS = [
    "language_exchange",
    "study_group",
    "cinema",
    "museums",
    "food",
    "photography",
    "volunteering",
    "other",
]


def _load_migration():
    spec = importlib.util.spec_from_file_location("migration_0017", MIGRATION_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def categories(engine) -> dict[str, tuple[str, str, str]]:
    with engine.connect() as connection:
        rows = connection.execute(sa.text("SELECT id, key, name, description FROM categories"))
        return {
            key: (str(uuid.UUID(str(id_))), name, description)
            for id_, key, name, description in rows
        }


def test_0017_is_the_single_head(database):  # noqa: F811
    config, _ = database
    script = ScriptDirectory.from_config(config)

    # 0018 (#171) follows it; the head is checked in test_0018_min_participants.py.
    assert script.get_revision("0018_min_participants").down_revision == "0017_more_categories"
    assert script.get_revision("0017_more_categories").down_revision == "0016_moderation_recheck"


def test_0017_list_matches_the_default_categories_and_is_self_contained():
    assert "import app" not in MIGRATION_PATH.read_text(encoding="utf-8")
    assert "from app" not in MIGRATION_PATH.read_text(encoding="utf-8")
    migration = _load_migration()
    defaults = {c.category_id: (c.name, c.description) for c in DEFAULT_CATEGORIES}

    assert [key for key, _, _ in migration.CATEGORIES] == NEW_KEYS
    for key, name, description in migration.CATEGORIES:
        assert defaults[key] == (name, description)
        assert len(name) <= 60 and len(description) <= 200
    assert migration.IDS == [category_id_for(key) for key in NEW_KEYS]


def test_upgrade_adds_the_categories_and_downgrade_removes_only_them(database):  # noqa: F811
    config, engine = database

    command.upgrade(config, "0017_more_categories")
    after = categories(engine)
    assert set(after) == {c.category_id for c in DEFAULT_CATEGORIES}
    assert len(after) == 18
    for key in NEW_KEYS:
        assert after[key][0] == str(category_id_for(key))

    command.downgrade(config, "0016_moderation_recheck")
    before = categories(engine)
    assert len(before) == 10 and set(before).isdisjoint(NEW_KEYS)
    assert {key: value for key, value in after.items() if key not in NEW_KEYS} == before

    command.upgrade(config, "0017_more_categories")
    assert categories(engine) == after
    assert foreign_key_problems(engine) == []


def _add_user(connection) -> uuid.UUID:
    user_id = uuid.uuid4()
    connection.execute(
        sa.text(
            "INSERT INTO users (id, email, password_hash, display_name, role, created_at) "
            "VALUES (:id, 'u@example.com', :hash, 'User', 'participant', CURRENT_TIMESTAMP)"
        ),
        {"id": user_id.hex, "hash": "x" * 60},
    )
    return user_id


def test_downgrade_stops_when_a_new_category_is_in_use(database):  # noqa: F811
    config, engine = database
    command.upgrade(config, "0017_more_categories")
    with engine.begin() as connection:
        user_id = _add_user(connection)
        connection.execute(
            sa.text(
                "INSERT INTO user_interests (user_id, category_id, experience_level) "
                "VALUES (:user, :category, 'beginner')"
            ),
            {"user": user_id.hex, "category": category_id_for("cinema").hex},
        )

    with pytest.raises(RuntimeError, match="still used"):
        command.downgrade(config, "0016_moderation_recheck")

    assert len(categories(engine)) == 18  # nothing was deleted
    with engine.connect() as connection:
        assert connection.execute(sa.text("SELECT COUNT(*) FROM user_interests")).scalar_one() == 1
        version = connection.execute(sa.text("SELECT version_num FROM alembic_version"))
        assert version.scalar_one() == "0017_more_categories"
