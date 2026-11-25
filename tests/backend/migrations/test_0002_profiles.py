"""Migration 0002 (profiles, interests and categories, #25) on an empty SQLite database.

The API tests create the tables from the models; this test runs the migrations themselves.
PostgreSQL's SQL can be checked without a database: `alembic upgrade head --sql`.
"""

import uuid
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.config import Config
from sqlalchemy.exc import IntegrityError

from alembic import command
from app.core.config import get_settings
from app.models.category import category_id
from app.recommendations.default_categories import DEFAULT_CATEGORIES

BACKEND_DIR = Path(__file__).resolve().parents[3] / "backend"


@pytest.fixture
def database(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'getin.db').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    # Without alembic.ini: its logging setup would replace pytest's log capture.
    config = Config()
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    engine = sa.create_engine(url)
    yield config, engine
    engine.dispose()
    get_settings.cache_clear()


def tables(engine) -> set[str]:
    return set(sa.inspect(engine).get_table_names())


def user_columns(engine) -> set[str]:
    return {column["name"] for column in sa.inspect(engine).get_columns("users")}


def add_user(connection, **values) -> str:
    user_id = uuid.uuid4().hex
    connection.execute(
        sa.text(
            "INSERT INTO users (id, email, password_hash, display_name, created_at) "
            "VALUES (:id, :email, 'x', 'Deniz', CURRENT_TIMESTAMP)"
        ),
        {"id": user_id, "email": f"{user_id}@example.com"},
    )
    for column, value in values.items():
        connection.execute(
            sa.text(f"UPDATE users SET {column} = :value WHERE id = :id"),
            {"value": value, "id": user_id},
        )
    return user_id


def test_categories_are_seeded_with_stable_ids(database):
    config, engine = database

    command.upgrade(config, "head")

    with engine.connect() as connection:
        rows = connection.execute(sa.text("SELECT id, slug, name, description FROM categories"))
        seeded = {(uuid.UUID(row.id), row.slug, row.name, row.description) for row in rows}
    expected = {
        (category_id(c.category_id), c.category_id, c.name, c.description)
        for c in DEFAULT_CATEGORIES
    }
    # The migration keeps its own copy of the list; it must match default_categories.py.
    assert seeded == expected


def test_profile_columns_and_rules(database):
    config, engine = database
    command.upgrade(config, "head")

    assert {"photo_url", "bio", "bio_status"} <= user_columns(engine)
    with engine.begin() as connection:
        user_id = add_user(connection)
        status = connection.execute(
            sa.text("SELECT bio_status FROM users WHERE id = :id"), {"id": user_id}
        ).scalar_one()
        assert status == "visible"
        connection.execute(
            sa.text(
                "INSERT INTO user_interests (user_id, category_id, experience_level) "
                "VALUES (:user_id, :category_id, 'intermediate')"
            ),
            {"user_id": user_id, "category_id": category_id("hiking").hex},
        )

    rejected = [
        "UPDATE users SET bio_status = 'hidden'",
        "UPDATE user_interests SET experience_level = 'expert'",
        # PK (user_id, category_id): each category once per user.
        "INSERT INTO user_interests SELECT user_id, category_id, 'beginner' FROM user_interests",
    ]
    for statement in rejected:
        with pytest.raises(IntegrityError), engine.begin() as connection:
            connection.execute(sa.text(statement))


def test_downgrade_removes_0002_and_upgrade_runs_again(database):
    config, engine = database
    command.upgrade(config, "head")

    command.downgrade(config, "0001_auth_tables")

    assert {"categories", "user_interests"}.isdisjoint(tables(engine))
    assert {"photo_url", "bio", "bio_status"}.isdisjoint(user_columns(engine))

    command.upgrade(config, "head")
    with engine.connect() as connection:
        count = connection.execute(sa.text("SELECT COUNT(*) FROM categories")).scalar_one()
    assert count == len(DEFAULT_CATEGORIES)
