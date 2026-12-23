"""Migration 0020 (uploaded profile photos, #167) on SQLite.

Uses the database fixture of test_0009_profiles.py (SQLite foreign keys enabled). The same
round trip was run on PostgreSQL by hand (alembic upgrade head / check / downgrade -1 /
upgrade head).
"""

import sqlalchemy as sa
from alembic.script import ScriptDirectory

from alembic import command

from .test_0009_profiles import add_user, database, foreign_key_problems, tables  # noqa: F401

PREVIOUS = "0019_moderator_board_access"


def add_photo(engine, user_id: str) -> None:
    with engine.begin() as connection:
        connection.execute(
            sa.text(
                "INSERT INTO user_photos (user_id, data, content_type, sha256, updated_at) "
                "VALUES (:user, :data, 'image/jpeg', :sha, CURRENT_TIMESTAMP)"
            ),
            {"user": user_id, "data": b"\xff\xd8\xff", "sha": "a" * 64},
        )


def test_0020_is_the_single_head(database):  # noqa: F811
    config, _ = database
    script = ScriptDirectory.from_config(config)

    assert script.get_heads() == ["0020_user_photos"]
    assert script.get_revision("0020_user_photos").down_revision == PREVIOUS


def test_upgrade_creates_the_table_and_downgrade_drops_it(database):  # noqa: F811
    config, engine = database
    command.upgrade(config, PREVIOUS)
    assert "user_photos" not in tables(engine)

    command.upgrade(config, "head")
    columns = {c["name"]: c for c in sa.inspect(engine).get_columns("user_photos")}
    assert set(columns) == {"user_id", "data", "content_type", "sha256", "updated_at"}
    assert not any(c["nullable"] for c in columns.values())
    assert sa.inspect(engine).get_pk_constraint("user_photos")["constrained_columns"] == ["user_id"]
    [foreign_key] = sa.inspect(engine).get_foreign_keys("user_photos")
    assert foreign_key["name"] == "fk_user_photos_user_id"
    assert foreign_key["options"].get("ondelete") == "CASCADE"

    command.downgrade(config, PREVIOUS)
    assert "user_photos" not in tables(engine)
    command.upgrade(config, "head")
    assert "user_photos" in tables(engine)
    assert foreign_key_problems(engine) == []


def test_photo_goes_with_the_user_row(database):  # noqa: F811
    config, engine = database
    command.upgrade(config, "head")
    with engine.begin() as connection:
        user_id = add_user(connection)
    add_photo(engine, user_id)

    with engine.begin() as connection:
        connection.execute(sa.text("DELETE FROM users WHERE id = :id"), {"id": user_id})
        assert connection.execute(sa.text("SELECT COUNT(*) FROM user_photos")).scalar_one() == 0
