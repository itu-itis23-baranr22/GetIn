"""Migration 0009 (profiles and interests, #25) and the whole migration chain on SQLite.

The API tests create the tables from the models; these tests run the migrations themselves,
with SQLite's foreign key checks switched on (they are off by default). PostgreSQL's SQL can be
checked without a database: `alembic upgrade head --sql`.
"""

import uuid
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from alembic import command
from app.core.config import get_settings
from app.models.category import category_id_for

BACKEND_DIR = Path(__file__).resolve().parents[3] / "backend"
PROFILE_COLUMNS = {"photo_url", "bio", "bio_status"}


def _foreign_keys_on(dbapi_connection, _record) -> None:
    dbapi_connection.execute("PRAGMA foreign_keys = ON")


@pytest.fixture
def database(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'getin.db').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    # Every engine created during the test, including the one in alembic/env.py.
    event.listen(Engine, "connect", _foreign_keys_on)
    # Without alembic.ini: its logging setup would replace pytest's log capture.
    config = Config()
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    engine = sa.create_engine(url)
    yield config, engine
    engine.dispose()
    event.remove(Engine, "connect", _foreign_keys_on)
    get_settings.cache_clear()


def tables(engine) -> set[str]:
    return set(sa.inspect(engine).get_table_names())


def user_columns(engine) -> set[str]:
    return {column["name"] for column in sa.inspect(engine).get_columns("users")}


def foreign_key_problems(engine) -> list:
    with engine.connect() as connection:
        return connection.execute(sa.text("PRAGMA foreign_key_check")).fetchall()


def add_user(connection) -> str:
    user_id = uuid.uuid4().hex
    connection.execute(
        sa.text(
            "INSERT INTO users (id, email, password_hash, display_name, created_at) "
            "VALUES (:id, :email, 'x', 'Deniz', CURRENT_TIMESTAMP)"
        ),
        {"id": user_id, "email": f"{user_id}@example.com"},
    )
    return user_id


def test_0009_is_part_of_a_single_chain(database):
    config, _ = database
    script = ScriptDirectory.from_config(config)

    assert len(script.get_heads()) == 1
    assert script.get_revision("0009_profiles").down_revision == "0008_moderation"
    # One linear chain 0001, 0002, ... without gaps or branches.
    numbers = [revision.revision[:4] for revision in script.walk_revisions()]
    assert numbers == [f"{number:04}" for number in range(len(numbers), 0, -1)]


def test_whole_chain_runs_up_and_down_with_foreign_keys(database):
    config, engine = database
    with engine.connect() as connection:
        assert connection.execute(sa.text("PRAGMA foreign_keys")).scalar_one() == 1

    command.upgrade(config, "head")
    assert {"categories", "notifications", "moderation_cases", "user_interests"} <= tables(engine)
    assert PROFILE_COLUMNS <= user_columns(engine)
    assert foreign_key_problems(engine) == []

    command.downgrade(config, "base")
    assert tables(engine) == {"alembic_version"}

    command.upgrade(config, "head")
    assert PROFILE_COLUMNS <= user_columns(engine)
    assert foreign_key_problems(engine) == []


def test_profile_columns_and_rules(database):
    config, engine = database
    command.upgrade(config, "head")

    with engine.begin() as connection:
        user_id = add_user(connection)
        status = connection.execute(
            sa.text("SELECT bio_status FROM users WHERE id = :id"), {"id": user_id}
        ).scalar_one()
        assert status == "visible"
        # Categories come from 0002_listings.
        connection.execute(
            sa.text(
                "INSERT INTO user_interests (user_id, category_id, experience_level) "
                "VALUES (:user_id, :category_id, 'intermediate')"
            ),
            {"user_id": user_id, "category_id": category_id_for("hiking").hex},
        )

    rejected = [
        "UPDATE users SET bio_status = 'hidden'",
        "UPDATE user_interests SET experience_level = 'expert'",
        # PK (user_id, category_id): each category once per user.
        "INSERT INTO user_interests SELECT user_id, category_id, 'beginner' FROM user_interests",
        # FK: only existing categories.
        f"UPDATE user_interests SET category_id = '{uuid.uuid4().hex}'",
        # FK RESTRICT: a category with interests cannot be deleted.
        "DELETE FROM categories",
    ]
    for statement in rejected:
        with pytest.raises(IntegrityError), engine.begin() as connection:
            connection.execute(sa.text(statement))


def test_downgrade_removes_only_0009(database):
    config, engine = database
    command.upgrade(config, "head")
    with engine.begin() as connection:
        user_id = add_user(connection)

    command.downgrade(config, "0008_moderation")

    assert "user_interests" not in tables(engine)
    assert PROFILE_COLUMNS.isdisjoint(user_columns(engine))
    # Earlier migrations and the user row are untouched.
    assert {"notifications", "board_messages", "moderation_cases"} <= tables(engine)
    assert {"deleted_at", "suspended_until", "banned_at"} <= user_columns(engine)
    with engine.connect() as connection:
        assert connection.execute(sa.text("SELECT COUNT(*) FROM categories")).scalar_one() == 10
        users = connection.execute(sa.text("SELECT id FROM users")).scalars().all()
    assert users == [user_id]

    command.upgrade(config, "head")
    assert PROFILE_COLUMNS <= user_columns(engine)
