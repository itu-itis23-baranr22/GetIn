"""Migration 0014 (attendance, ratings, blocks, no-show disputes, #49) on SQLite.

Uses the database fixture of test_0009_profiles.py: migrations run with SQLite's foreign key
checks switched on. The moderation_cases CHECK constraints change only on PostgreSQL (see the
migration).
"""

import uuid

import pytest
import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError

from alembic import command

from .test_0009_profiles import add_user, database, foreign_key_problems, tables  # noqa: F401

NEW_TABLES = {"attendance", "ratings", "blocks", "no_show_disputes"}


def add_listing(connection, organizer_id: str) -> str:
    listing_id = uuid.uuid4().hex
    category_id = connection.execute(sa.text("SELECT id FROM categories LIMIT 1")).scalar_one()
    connection.execute(
        sa.text(
            "INSERT INTO listings (id, organizer_id, category_id, title, description, start_time, "
            "duration_minutes, capacity, difficulty, location_lat, location_lng, "
            "location_address, area_district, area_city, area_center_lat, area_center_lng, "
            "cost_type, join_mode, audience, status, moderation_status, created_at, updated_at) "
            "VALUES (:id, :organizer, :category, 'Yürüyüş', 'x', CURRENT_TIMESTAMP, 60, 4, "
            "'beginner', 41.0, 29.0, 'Moda', 'Kadıköy', 'İstanbul', 41.0, 29.0, 'free', 'open', "
            "'everyone', 'open', 'visible', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        ),
        {"id": listing_id, "organizer": organizer_id, "category": category_id},
    )
    return listing_id


def add_join_request(connection, listing_id: str, user_id: str, last_minute: bool) -> None:
    connection.execute(
        sa.text(
            "INSERT INTO join_requests (id, listing_id, applicant_id, status, requested_at, "
            "promoted_from_waitlist, last_minute_cancellation, created_at, updated_at) VALUES "
            "(:id, :listing, :user, 'withdrawn', CURRENT_TIMESTAMP, 0, :late, "
            "CURRENT_TIMESTAMP, '2026-11-01 10:00:00')"
        ),
        {"id": uuid.uuid4().hex, "listing": listing_id, "user": user_id, "late": last_minute},
    )


def test_0014_adds_tables_and_backfills_last_minute_times(database):  # noqa: F811
    config, engine = database
    command.upgrade(config, "0013_club_memberships")
    with engine.begin() as connection:
        organizer, late, early = (add_user(connection) for _ in range(3))
        listing_id = add_listing(connection, organizer)
        add_join_request(connection, listing_id, late, True)
        add_join_request(connection, listing_id, early, False)

    command.upgrade(config, "head")

    assert NEW_TABLES <= tables(engine)
    with engine.connect() as connection:
        rows = dict(
            connection.execute(
                sa.text("SELECT applicant_id, last_minute_cancelled_at FROM join_requests")
            ).all()
        )
        late_cancellation = connection.execute(
            sa.text("SELECT late_cancellation FROM listings")
        ).scalar_one()
    assert str(rows[late]).startswith("2026-11-01 10:00:00")
    assert rows[early] is None
    assert late_cancellation in (0, False)
    assert foreign_key_problems(engine) == []


def test_0014_constraints(database):  # noqa: F811
    config, engine = database
    command.upgrade(config, "head")
    with engine.begin() as connection:
        rater, ratee = add_user(connection), add_user(connection)
        listing_id = add_listing(connection, rater)

    def rating(stars, rater_id=rater, ratee_id=ratee):
        with engine.begin() as connection:
            connection.execute(
                sa.text(
                    "INSERT INTO ratings (id, listing_id, rater_id, ratee_id, stars, created_at) "
                    "VALUES (:id, :listing, :rater, :ratee, :stars, CURRENT_TIMESTAMP)"
                ),
                {
                    "id": uuid.uuid4().hex,
                    "listing": listing_id,
                    "rater": rater_id,
                    "ratee": ratee_id,
                    "stars": stars,
                },
            )

    rating(4)
    for bad in ((4,), (0, rater, uuid.uuid4().hex), (6, ratee, rater), (3, rater, rater)):
        with pytest.raises(IntegrityError):
            rating(*bad)

    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            sa.text(
                "INSERT INTO blocks (blocker_id, blocked_id, created_at) "
                "VALUES (:u, :u, CURRENT_TIMESTAMP)"
            ),
            {"u": rater},
        )


def test_downgrade_removes_only_0014(database):  # noqa: F811
    config, engine = database
    command.upgrade(config, "head")
    with engine.begin() as connection:
        user_id = add_user(connection)
        add_listing(connection, user_id)

    command.downgrade(config, "0013_club_memberships")

    assert not NEW_TABLES & tables(engine)
    listing_columns = {c["name"] for c in sa.inspect(engine).get_columns("listings")}
    request_columns = {c["name"] for c in sa.inspect(engine).get_columns("join_requests")}
    assert "late_cancellation" not in listing_columns
    assert "last_minute_cancelled_at" not in request_columns
    with engine.connect() as connection:
        assert connection.execute(sa.text("SELECT COUNT(*) FROM listings")).scalar_one() == 1

    command.upgrade(config, "head")
    assert NEW_TABLES <= tables(engine)
