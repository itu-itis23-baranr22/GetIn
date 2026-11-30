"""Migration 0012 (listing and category embeddings, #35) on SQLite.

On PostgreSQL the embedding columns are pgvector `vector(768)` and the migration creates the
extension; on SQLite they are text (JSON). Uses the database fixture of test_0009_profiles.py.
"""

import json
import uuid

import pytest
import sqlalchemy as sa
from alembic.script import ScriptDirectory
from sqlalchemy.exc import IntegrityError

from alembic import command
from app.models.category import category_id_for

from .test_0009_profiles import add_user, database, foreign_key_problems, tables  # noqa: F401

EMBEDDING_TABLES = {"listing_embeddings", "category_embeddings"}


def test_0012_is_part_of_a_single_chain(database):  # noqa: F811
    config, _ = database
    script = ScriptDirectory.from_config(config)

    assert len(script.get_heads()) == 1
    assert (
        script.get_revision("0012_recommendation_embeddings").down_revision
        == "0011_listing_parse_requests"
    )
    # One linear chain 0001, 0002, ... without gaps or branches.
    numbers = [revision.revision[:4] for revision in script.walk_revisions()]
    assert numbers == [f"{number:04}" for number in range(len(numbers), 0, -1)]


def add_listing(connection, organizer_id: str) -> str:
    listing_id = uuid.uuid4().hex
    connection.execute(
        sa.text(
            "INSERT INTO listings (id, organizer_id, category_id, title, description, start_time,"
            " duration_minutes, capacity, difficulty, location_lat, location_lng,"
            " location_address, area_district, area_city, area_center_lat, area_center_lng,"
            " cost_type, join_mode, audience, status, moderation_status, created_at,"
            " updated_at) VALUES (:id, :organizer, :category, 'Yürüyüş', '', CURRENT_TIMESTAMP,"
            " 60, 4, 'beginner', 41.1, 29.0, 'x', 'Sarıyer', 'İstanbul', 41.1, 29.0, 'free',"
            " 'open', 'everyone', 'open', 'visible', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        ),
        {"id": listing_id, "organizer": organizer_id, "category": category_id_for("hiking").hex},
    )
    return listing_id


def test_tables_and_rules(database):  # noqa: F811
    config, engine = database
    command.upgrade(config, "head")
    assert EMBEDDING_TABLES <= tables(engine)

    vector = json.dumps([0.5] * 768)
    with engine.begin() as connection:
        listing_id = add_listing(connection, add_user(connection))
        connection.execute(
            sa.text(
                "INSERT INTO listing_embeddings (listing_id, embedding, model, text_hash,"
                " updated_at) VALUES (:id, :vector, 'gemini-embedding-001', :hash,"
                " CURRENT_TIMESTAMP)"
            ),
            {"id": listing_id, "vector": vector, "hash": "a" * 64},
        )
        connection.execute(
            sa.text(
                "INSERT INTO category_embeddings (category_id, embedding, model, updated_at)"
                " VALUES (:id, :vector, 'gemini-embedding-001', CURRENT_TIMESTAMP)"
            ),
            {"id": category_id_for("hiking").hex, "vector": vector},
        )
    assert foreign_key_problems(engine) == []

    # FK: only existing listings; deleting the listing deletes its embedding (CASCADE).
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            sa.text(
                "INSERT INTO listing_embeddings (listing_id, embedding, model, text_hash,"
                " updated_at) VALUES (:id, :vector, 'm', 'h', CURRENT_TIMESTAMP)"
            ),
            {"id": uuid.uuid4().hex, "vector": vector},
        )
    with engine.begin() as connection:
        connection.execute(sa.text("DELETE FROM listings"))
        remaining = connection.execute(sa.text("SELECT COUNT(*) FROM listing_embeddings"))
        assert remaining.scalar_one() == 0


def test_downgrade_removes_only_0012(database):  # noqa: F811
    config, engine = database
    command.upgrade(config, "head")

    command.downgrade(config, "0011_listing_parse_requests")

    assert EMBEDDING_TABLES.isdisjoint(tables(engine))
    # 0011 and the earlier tables stay.
    assert {"listing_parse_requests", "user_interests", "listings", "categories"} <= tables(engine)

    command.upgrade(config, "head")
    assert EMBEDDING_TABLES <= tables(engine)
