"""backend/scripts/seed_past_activities.py (#56): past activities for the demo.

P1 ended 2 h ago (attendance open), P2 ended 48 h ago (rating open). The script is run through
main() against its own database from DATABASE_URL: a SQLite file, and the TEST_DATABASE_URL
PostgreSQL database (in a schema of its own) when that is set.
"""

import os
import sys
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import create_engine, func, inspect, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401  (tabloların metadata'ya kaydolması için)
from app.core.config import get_settings
from app.core.security import hash_password, verify_password
from app.models.base import Base
from app.models.category import Category, category_id_for
from app.models.embedding import CategoryEmbedding, ListingEmbedding
from app.models.listing import (
    Audience,
    CostType,
    Difficulty,
    JoinMode,
    Listing,
    ListingStatus,
    ModerationStatus,
)
from app.models.notification import Notification
from app.models.participation import JoinRequest, JoinRequestStatus
from app.models.user import User, UserInterest, UserRole
from app.recommendations import DEFAULT_CATEGORIES
from app.services import rating_service

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "backend" / "scripts"))
import seed_demo
import seed_past_activities as script

NOW = datetime(2026, 12, 25, 14, 0, tzinfo=UTC)  # 17:00 in Istanbul
ORGANIZER = "organizer@itu.edu.tr"
PARTICIPANT = "participant@itu.edu.tr"
OTHER = "real-user@example.com"  # a real account on example.com, not a seed address
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch):
    monkeypatch.setattr("app.core.clock.now", lambda: NOW)


@pytest.fixture(autouse=True)
def fast_hashing(monkeypatch):
    monkeypatch.setenv("BCRYPT_ROUNDS", "4")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _sqlite(tmp_path):
    url = f"sqlite:///{tmp_path / 'demo.db'}"
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    yield url, engine
    engine.dispose()


def _postgres():
    if not TEST_DATABASE_URL:
        pytest.skip("TEST_DATABASE_URL is not set")
    admin = create_engine(TEST_DATABASE_URL)
    if admin.dialect.name != "postgresql":
        admin.dispose()
        pytest.skip("TEST_DATABASE_URL is not a PostgreSQL database")
    schema = f"test_seed_past_{uuid.uuid4().hex[:12]}"
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    url = (
        make_url(TEST_DATABASE_URL)
        .update_query_dict({"options": f"-csearch_path={schema}"})
        .render_as_string(hide_password=False)
    )
    engine = create_engine(url)
    # The embedding tables need the pgvector type, which is not on this schema's search path.
    skipped = {ListingEmbedding.__table__, CategoryEmbedding.__table__}
    Base.metadata.create_all(
        engine,
        tables=[table for table in Base.metadata.sorted_tables if table not in skipped],
    )
    try:
        yield url, engine
    finally:
        engine.dispose()
        with admin.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


@pytest.fixture(params=["sqlite", "postgresql"])
def database(request, tmp_path, monkeypatch):
    """(sessionmaker, url) of a database with categories and three real accounts;
    DATABASE_URL points to it."""
    source = _sqlite(tmp_path) if request.param == "sqlite" else _postgres()
    url, engine = next(source)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as db:
        for category in DEFAULT_CATEGORIES:
            db.add(
                Category(
                    id=category_id_for(category.category_id),
                    key=category.category_id,
                    name=category.name,
                    description=category.description,
                )
            )
        for email, name in (
            (ORGANIZER, "Ada Organizer"),
            (PARTICIPANT, "Can Participant"),
            (OTHER, "Real User"),
        ):
            db.add(
                User(
                    email=email,
                    password_hash=hash_password("x" * 10),
                    display_name=name,
                )
            )
        db.commit()
    monkeypatch.setenv("DATABASE_URL", url)
    yield factory
    next(source, None)


def run(*args: str) -> int:
    return script.main(list(args))


def table_counts(factory) -> dict[str, int]:
    with factory() as db:
        names = set(inspect(db.connection()).get_table_names())
        return {
            table.name: db.scalar(select(func.count()).select_from(table))
            for table in Base.metadata.sorted_tables
            if table.name in names
        }


def past_listings(factory) -> list[Listing]:
    with factory() as db:
        ids = script.past_listing_ids()
        return list(db.scalars(select(Listing).where(Listing.id.in_(ids))).all())


def user(factory, email: str) -> User:
    with factory() as db:
        return db.scalar(select(User).where(User.email == email))


# ───────── P1 and P2 ─────────


def test_p1_ended_two_hours_ago_has_attendance_open(database, capsys):
    code = run("--organizer", ORGANIZER, "--participant", PARTICIPANT, "--ended-hours-ago", "2")

    assert code == 0, capsys.readouterr().out
    (listing,) = past_listings(database)
    with database() as db:
        listing = db.get(Listing, listing.id)
        assert listing.status is ListingStatus.COMPLETED
        assert listing.moderation_status is ModerationStatus.VISIBLE
        assert listing.area_district == "Sarıyer"  # İTÜ Ayazağa by default
        assert listing.capacity == 2
        assert rating_service.has_ended(listing, NOW)
        assert not rating_service.attendance_final(listing, NOW)
        assert not rating_service.rating_window_open(listing, NOW)
        (request,) = listing.join_requests
        assert request.status is JoinRequestStatus.APPROVED
        assert request.applicant.email == PARTICIPANT
        assert listing.start_time + timedelta(minutes=30) == NOW - timedelta(hours=2)
        assert listing.created_at < NOW - timedelta(days=1)  # not in today's listing limit
        reminder = db.scalar(select(Notification).where(Notification.listing_id == listing.id))
        assert reminder.title == "Mark attendance"
        assert reminder.user_id == listing.organizer_id
    out = capsys.readouterr().out
    assert "OK:" in out and "attendance open" in out and "UNEXPECTED" not in out


def test_p2_ended_48_hours_ago_has_rating_open(database, capsys):
    code = run(
        "--organizer",
        ORGANIZER,
        "--participant",
        PARTICIPANT,
        "--ended-hours-ago",
        "48",
    )

    assert code == 0, capsys.readouterr().out
    (listing,) = past_listings(database)
    with database() as db:
        listing = db.get(Listing, listing.id)
        assert listing.status is ListingStatus.COMPLETED
        assert rating_service.rating_window_open(listing, NOW)
        notified = set(
            db.scalars(
                select(Notification.user_id).where(
                    Notification.listing_id == listing.id,
                    Notification.title == "Rate the participants",
                )
            ).all()
        )
        assert notified == {listing.organizer_id, user(database, PARTICIPANT).id}
    assert "rating open" in capsys.readouterr().out


def test_p1_and_p2_in_one_run_with_count_and_fake_participants(database):
    code = run(
        "--organizer", ORGANIZER,
        "--participant", PARTICIPANT,
        "--create-participants", "3",
        "--ended-hours-ago", "2,48",
        "--count", "2",
    )  # fmt: skip

    assert code == 0
    listings = past_listings(database)
    assert len(listings) == 4
    assert len({item.title for item in listings}) == 4
    assert len({item.category_id for item in listings}) == 4
    assert len({item.area_district for item in listings}) == 4
    with database() as db:
        states = []
        for item in listings:
            listing = db.get(Listing, item.id)
            assert len(listing.join_requests) == 4  # the real participant and 3 fake ones
            assert listing.capacity == 5
            states.append(rating_service.rating_window_open(listing, NOW))
        assert sorted(states) == [False, False, True, True]
        fakes = db.scalars(select(User).where(User.email.like("seed-past-%@example.com"))).all()
        assert len(fakes) == 3
        for fake in fakes:
            assert verify_password(seed_demo.SEED_PASSWORD, fake.password_hash)
            assert " " in fake.display_name
            assert db.scalar(
                select(func.count())
                .select_from(UserInterest)
                .where(UserInterest.user_id == fake.id)
            )


def test_running_again_adds_activities_and_reuses_fake_participants(database):
    for _ in range(2):
        assert (
            run(
                "--organizer",
                ORGANIZER,
                "--create-participants",
                "2",
                "--ended-hours-ago",
                "2",
            )
            == 0
        )

    assert len(past_listings(database)) == 2
    with database() as db:
        assert (
            db.scalar(select(func.count()).select_from(User).where(User.email.like("seed-past-%")))
            == 2
        )
        assert db.scalar(select(func.count()).select_from(UserInterest)) == 4


# ───────── refusals ─────────


def test_unknown_email_stops_without_writing(database, capsys):
    before = table_counts(database)

    code = run(
        "--organizer",
        ORGANIZER,
        "--participant",
        "nobody@example.com",
        "--ended-hours-ago",
        "2",
    )

    assert code == 2
    assert "nobody@example.com" in capsys.readouterr().out
    assert table_counts(database) == before


def test_organizer_cannot_be_a_participant(database, capsys):
    before = table_counts(database)

    code = run(
        "--organizer",
        ORGANIZER,
        "--participant",
        ORGANIZER.upper(),
        "--ended-hours-ago",
        "2",
    )

    assert code == 2
    assert "organizer cannot also be a participant" in capsys.readouterr().out
    assert table_counts(database) == before


def test_remote_database_needs_allow_remote_and_url_is_never_printed(monkeypatch, capsys):
    monkeypatch.setenv("DATABASE_URL", "postgresql://demo:s3cret@db.neon.example.org/neondb")

    code = run("--cleanup", "--dry-run")

    assert code == 2
    out = capsys.readouterr().out
    assert "--allow-remote" in out
    assert "s3cret" not in out and "neon.example.org" not in out and "demo:" not in out


def test_connection_error_does_not_print_the_server(monkeypatch, capsys):
    monkeypatch.setenv("DATABASE_URL", "postgresql://demo:s3cret@127.0.0.1:1/neondb")

    assert run("--cleanup", "--dry-run", "--allow-remote") == 2
    out = capsys.readouterr().out
    assert "s3cret" not in out and "127.0.0.1" not in out


def test_database_url_comes_only_from_the_environment(monkeypatch, capsys):
    monkeypatch.delenv("DATABASE_URL", raising=False)

    assert run("--cleanup") == 2
    assert "DATABASE_URL is not set" in capsys.readouterr().out


def test_dry_run_writes_nothing(database, capsys):
    before = table_counts(database)

    code = run(
        "--organizer", ORGANIZER, "--participant", PARTICIPANT, "--create-participants", "2",
        "--ended-hours-ago", "2,48", "--make-moderator", OTHER, "--dry-run",
    )  # fmt: skip

    assert code == 0
    out = capsys.readouterr().out
    assert "[dry run] 2 past activities" in out
    assert "Would make" in out
    assert table_counts(database) == before
    assert user(database, OTHER).role is UserRole.PARTICIPANT


def test_make_moderator_only_changes_the_role(database, capsys):
    before = table_counts(database)

    assert run("--make-moderator", OTHER) == 0

    assert user(database, OTHER).role is UserRole.MODERATOR
    assert table_counts(database) == before
    assert run("--make-moderator", "nobody@example.com") == 2


# ───────── cleanup ─────────


def _real_listing_with_participant(factory) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    """A real listing of the organizer, the participant approved, a notification about it."""
    with factory() as db:
        organizer, participant = user(factory, ORGANIZER), user(factory, PARTICIPANT)
        listing = Listing(
            organizer_id=organizer.id,
            category_id=category_id_for("hiking"),
            title="Real hike",
            description="A real listing.",
            start_time=NOW + timedelta(days=3),
            duration_minutes=120,
            capacity=4,
            difficulty=Difficulty.BEGINNER,
            location_lat=41.1795,
            location_lng=28.985,
            location_address="Bahçeköy",
            area_district="Sarıyer",
            area_city="İstanbul",
            area_center_lat=41.17,
            area_center_lng=29.05,
            cost_type=CostType.FREE,
            join_mode=JoinMode.APPROVAL_REQUIRED,
            audience=Audience.EVERYONE,
        )
        db.add(listing)
        db.flush()
        request = JoinRequest(
            listing_id=listing.id,
            applicant_id=participant.id,
            status=JoinRequestStatus.APPROVED,
            requested_at=NOW,
            approved_at=NOW,
        )
        db.add(request)
        db.flush()
        notification = Notification(
            user_id=participant.id,
            type="join_request_approved",
            title="Approved",
            body="You can join.",
            listing_id=listing.id,
            join_request_id=request.id,
        )
        db.add(notification)
        db.commit()
        return listing.id, request.id, notification.id


def test_cleanup_deletes_only_seed_rows(database, capsys):
    with database() as db:
        seed_demo.seed(db, NOW)
    assert run(
        "--organizer", ORGANIZER, "--participant", PARTICIPANT, "--create-participants", "2",
        "--ended-hours-ago", "2,48",
    ) == 0  # fmt: skip
    real_listing, real_request, real_notification = _real_listing_with_participant(database)
    with database() as db:
        seed_users = db.scalar(
            select(func.count()).select_from(User).where(User.email.like("seed-%@example.com"))
        )
    assert seed_users == len(seed_demo.USERS) + len(seed_demo.ORGANIZERS) + 2
    before = table_counts(database)
    capsys.readouterr()

    assert run("--cleanup", "--dry-run") == 0
    preview = capsys.readouterr().out
    assert "[dry run] Rows to delete:" in preview and "'listings': 22" in preview
    assert table_counts(database) == before

    assert run("--cleanup") == 0

    with database() as db:
        emails = set(db.scalars(select(User.email)).all())
        assert emails == {ORGANIZER, PARTICIPANT, OTHER}
        assert set(db.scalars(select(Listing.id)).all()) == {real_listing}
        assert set(db.scalars(select(JoinRequest.id)).all()) == {real_request}
        assert set(db.scalars(select(Notification.id)).all()) == {real_notification}
        assert db.scalar(select(func.count()).select_from(UserInterest)) == 0
    assert run("--cleanup") == 0  # nothing left to delete
    assert "Rows to delete: none" in capsys.readouterr().out
