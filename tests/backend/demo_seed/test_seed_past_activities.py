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
from app.core.security import email_fingerprint, hash_password, verify_password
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
from app.models.trust import Attendance, Rating
from app.models.university import University, UniversityDomain, university_id_for
from app.models.user import BioStatus, ExperienceLevel, User, UserInterest, UserRole
from app.models.verification import StudentVerificationRequest
from app.recommendations import DEFAULT_CATEGORIES
from app.services import rating_service, trust_service

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "backend" / "scripts"))
import seed_demo
import seed_past_activities as script

NOW = datetime(2026, 12, 25, 14, 0, tzinfo=UTC)  # 17:00 in Istanbul
ORGANIZER = "organizer@itu.edu.tr"
PARTICIPANT = "participant@itu.edu.tr"
OTHER = "real-user@example.com"  # a real account on example.com, not a seed address
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
ITU = university_id_for("itu")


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
    """(sessionmaker, url) of a database with categories, İTÜ (as migration 0003 adds it) and
    three real accounts; DATABASE_URL points to it."""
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
        db.add(University(id=ITU, name="İstanbul Teknik Üniversitesi"))
        db.flush()
        db.add(UniversityDomain(domain="itu.edu.tr", university_id=ITU))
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
        expected = sum(len(p.interests) for p in script.FAKE_PEOPLE[:2])
        assert db.scalar(select(func.count()).select_from(UserInterest)) == expected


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


# ───────── --with-ratings ─────────

NO_SHOW = "seed-past-elif-yildirim@example.com"  # the first fake participant
RATED_RUN = (
    "--organizer", ORGANIZER,
    "--participant", PARTICIPANT,
    "--create-participants", "4",
    "--ended-hours-ago", "96,120,144",
    "--with-ratings",
    "--no-show", NO_SHOW,
)  # fmt: skip


def ratings_of(factory) -> list[Rating]:
    with factory() as db:
        return list(db.scalars(select(Rating)).all())


def test_with_ratings_writes_final_attendance_and_ratings(database, capsys):
    assert run(*RATED_RUN) == 0, capsys.readouterr().out

    listings = sorted(past_listings(database), key=lambda item: item.start_time, reverse=True)
    first = listings[0]  # ended 96 h ago: the first activity of the run has the no-show
    no_show = user(database, NO_SHOW)
    with database() as db:
        marks = db.scalars(select(Attendance)).all()
        assert len(marks) == 3 * 5
        assert {(m.listing_id, m.user_id) for m in marks if m.status == "no_show"} == {
            (first.id, no_show.id)
        }
        for listing in listings:
            listing = db.get(Listing, listing.id)
            assert listing.status is ListingStatus.COMPLETED
            assert not rating_service.rating_window_open(listing, NOW)
        # No notifications for activities that ended long ago.
        assert db.scalar(select(func.count()).select_from(Notification)) == 0

    ratings = ratings_of(database)
    assert len(ratings) == 5 * 4 + 2 * (6 * 5)  # 5 attendees in the first, 6 in the others
    keys = [(r.listing_id, r.rater_id, r.ratee_id) for r in ratings]
    assert len(keys) == len(set(keys))  # once per rater, ratee and activity
    assert all(r.rater_id != r.ratee_id for r in ratings)
    in_first = [r for r in ratings if r.listing_id == first.id]
    assert no_show.id not in {r.rater_id for r in in_first} | {r.ratee_id for r in in_first}
    stars = [r.stars for r in ratings]
    assert set(stars) <= {3, 4, 5} and 3 in stars and 5 in stars
    assert stars.count(3) < stars.count(4) + stars.count(5)


def test_trust_of_counts_the_ratings_and_the_no_show_penalty(database, capsys):
    assert run(*RATED_RUN) == 0
    out = capsys.readouterr().out

    ratings = ratings_of(database)
    with database() as db:
        for email, expected_count in (
            (ORGANIZER, 4 + 5 + 5),
            (PARTICIPANT, 4 + 5 + 5),
            (NO_SHOW, 10),
            ("seed-past-emre-koc@example.com", 4 + 5 + 5),
        ):
            account = db.scalar(select(User).where(User.email == email))
            received = [r.stars for r in ratings if r.ratee_id == account.id]
            trust = trust_service.trust_of(db, account, NOW)
            penalty = trust_service.NO_SHOW_PENALTY if email == NO_SHOW else 0
            assert trust.rating_count == expected_count == len(received)
            assert trust.score == round(sum(received) / len(received) - penalty, 1)
            assert not trust.is_new_member and not trust.often_cancels
            assert f"<{email}>: {trust.score:.1f} ({expected_count} rating(s)" in out
    assert f"<{NO_SHOW}>: " in out and "1 no-show(s)" in out


@pytest.mark.parametrize("hours", ["48", "72", "96,48"])
def test_with_ratings_refuses_activities_newer_than_72_hours(database, capsys, hours):
    before = table_counts(database)

    code = run(
        "--organizer",
        ORGANIZER,
        "--participant",
        PARTICIPANT,
        "--ended-hours-ago",
        hours,
        "--with-ratings",
    )

    assert code == 2
    assert "more than 72 h ago" in capsys.readouterr().out
    assert table_counts(database) == before


@pytest.mark.parametrize(
    "extra,message",
    [
        (("--no-show", PARTICIPANT), "--no-show needs --with-ratings"),
        (("--with-ratings", "--no-show", ORGANIZER), "--no-show must name participants"),
        (("--with-ratings", "--no-show", OTHER), "--no-show must name participants"),
    ],
)
def test_no_show_must_be_a_participant_of_a_rated_run(database, capsys, extra, message):
    before = table_counts(database)

    code = run(
        "--organizer", ORGANIZER, "--participant", PARTICIPANT, "--ended-hours-ago", "96", *extra
    )

    assert code == 2
    assert message in capsys.readouterr().out
    assert table_counts(database) == before


def test_dry_run_with_ratings_writes_nothing(database, capsys):
    before = table_counts(database)

    assert run(*RATED_RUN, "--dry-run") == 0

    out = capsys.readouterr().out
    assert "with ratings: 20, no-show: " + NO_SHOW in out
    assert "with ratings: 30" in out
    assert table_counts(database) == before


def test_cleanup_deletes_seeded_attendance_and_ratings_but_keeps_real_ones(database):
    assert run(*RATED_RUN) == 0
    real_listing, _, _ = _real_listing_with_participant(database)
    organizer, participant = user(database, ORGANIZER), user(database, PARTICIPANT)
    with database() as db:
        db.add(
            Rating(
                listing_id=real_listing,
                rater_id=participant.id,
                ratee_id=organizer.id,
                stars=5,
                created_at=NOW,
            )
        )
        db.add(
            Attendance(
                listing_id=real_listing, user_id=participant.id, status="attended", marked_at=NOW
            )
        )
        db.commit()

    assert run("--cleanup") == 0

    with database() as db:
        (rating,) = db.scalars(select(Rating)).all()
        assert (rating.listing_id, rating.rater_id) == (real_listing, participant.id)
        (mark,) = db.scalars(select(Attendance)).all()
        assert mark.listing_id == real_listing
        assert trust_service.trust_of(db, db.get(User, organizer.id), NOW).rating_count == 0


# ───────── personas ─────────

CATEGORY_KEYS = {category.category_id for category in DEFAULT_CATEGORIES}


def test_personas_are_twelve_with_the_demo_accounts_first():
    emails = [script.fake_person_email(p.name) for p in script.FAKE_PEOPLE]
    assert len(script.FAKE_PEOPLE) == 12 == len(set(emails))
    assert emails[:4] == [
        "seed-past-elif-yildirim@example.com",
        "seed-past-burak-sahin@example.com",
        "seed-past-selin-aydin@example.com",
        "seed-past-emre-koc@example.com",
    ]
    for persona in script.FAKE_PEOPLE:
        assert 20 <= len(persona.bio) <= 500 and persona.bio.endswith(".")
        assert 2 <= len(persona.interests) <= 4
        keys = [key for key, _ in persona.interests]
        assert set(keys) <= CATEGORY_KEYS and len(keys) == len(set(keys))
    levels = {level for p in script.FAKE_PEOPLE for _, level in p.interests}
    assert levels == set(ExperienceLevel)
    assert 4 <= sum(p.verified for p in script.FAKE_PEOPLE) <= 8


def test_create_participants_writes_the_persona_profiles(database):
    assert (
        run("--organizer", ORGANIZER, "--create-participants", "12", "--ended-hours-ago", "2") == 0
    )

    with database() as db:
        for persona in script.FAKE_PEOPLE:
            account = db.scalar(
                select(User).where(User.email == script.fake_person_email(persona.name))
            )
            assert account.display_name == persona.name
            assert account.bio == persona.bio and account.bio_status is BioStatus.VISIBLE
            interests = {
                (i.category_id, i.experience_level)
                for i in db.scalars(select(UserInterest).where(UserInterest.user_id == account.id))
            }
            assert interests == {(category_id_for(k), lvl) for k, lvl in persona.interests}
            if persona.verified:
                assert account.verified_university_id == ITU
                assert account.verified_at is not None
                assert account.student_email_hash == email_fingerprint(account.email)
            else:
                assert account.verified_university_id is None
                assert account.student_email_hash is None and account.verified_at is None
        # The persona's own example.com address is fingerprinted, never a school address, and no
        # verification link (token) is created.
        assert db.scalar(select(func.count()).select_from(StudentVerificationRequest)) == 0


def test_running_again_updates_existing_persona_profiles(database):
    email = script.fake_person_email(script.FAKE_PEOPLE[0].name)
    with database() as db:
        db.add(
            User(
                id=seed_demo.seed_id(email),
                email=email,
                password_hash="x" * 60,
                display_name="Old name",
                bio="Old bio.",
            )
        )
        db.add(
            UserInterest(
                user_id=seed_demo.seed_id(email),
                category_id=category_id_for("sports"),
                experience_level=ExperienceLevel.ADVANCED,
            )
        )
        db.commit()

    assert (
        run("--organizer", ORGANIZER, "--create-participants", "1", "--ended-hours-ago", "2") == 0
    )

    persona = script.FAKE_PEOPLE[0]
    account = user(database, email)
    assert (account.display_name, account.bio) == (persona.name, persona.bio)
    assert account.verified_university_id == ITU
    assert verify_password(seed_demo.SEED_PASSWORD, account.password_hash)
    with database() as db:
        keys = set(
            db.scalars(
                select(Category.key)
                .join(UserInterest, UserInterest.category_id == Category.id)
                .where(UserInterest.user_id == account.id)
            )
        )
    assert keys == {key for key, _ in persona.interests}


def test_without_the_university_nobody_is_verified(database, capsys):
    with database() as db:
        db.execute(UniversityDomain.__table__.delete())
        db.commit()

    assert (
        run("--organizer", ORGANIZER, "--create-participants", "2", "--ended-hours-ago", "2") == 0
    )

    assert "nobody is verified" in capsys.readouterr().out
    assert user(database, script.fake_person_email("Elif Yıldırım")).verified_university_id is None


# ───────── password of the seed accounts ─────────

REMOTE_URL = "postgresql://demo:s3cret@db.neon.example.org/neondb"
OWN_PASSWORD = "a-private-demo-password"
CREATE = ("--organizer", ORGANIZER, "--ended-hours-ago", "48", "--create-participants", "2")


@pytest.fixture
def as_remote(monkeypatch):
    """The test database is treated like one that is not local; nothing else is contacted."""
    monkeypatch.setattr(seed_demo, "_is_local", lambda url: False)
    monkeypatch.delenv("SEED_DEMO_PASSWORD", raising=False)


@pytest.mark.parametrize("action", [CREATE, ("--reset-passwords",)])
@pytest.mark.parametrize("password", [None, "short", "x" * 11, seed_demo.SEED_PASSWORD])
def test_remote_seed_accounts_need_their_own_password(monkeypatch, capsys, action, password):
    monkeypatch.setenv("DATABASE_URL", REMOTE_URL)
    monkeypatch.setattr(script, "create_engine", lambda *_, **__: pytest.fail("connected"))
    monkeypatch.delenv("SEED_DEMO_PASSWORD", raising=False)
    if password is not None:
        monkeypatch.setenv("SEED_DEMO_PASSWORD", password)

    assert run(*action, "--allow-remote") == 2
    out = capsys.readouterr().out
    assert "SEED_DEMO_PASSWORD" in out
    assert "s3cret" not in out and "neon.example.org" not in out


def test_remote_fake_participants_get_the_private_password(
    database, as_remote, monkeypatch, capsys
):
    monkeypatch.setenv("SEED_DEMO_PASSWORD", OWN_PASSWORD)

    assert run(*CREATE, "--allow-remote") == 0

    out = capsys.readouterr().out
    assert OWN_PASSWORD not in out and seed_demo.SEED_PASSWORD not in out
    account = user(database, script.fake_person_email(script.FAKE_PEOPLE[0].name))
    assert verify_password(OWN_PASSWORD, account.password_hash)
    assert not verify_password(seed_demo.SEED_PASSWORD, account.password_hash)


def test_remote_run_without_fake_participants_needs_no_password(database, as_remote):
    args = ("--organizer", ORGANIZER, "--participant", PARTICIPANT, "--ended-hours-ago", "2")

    assert run(*args, "--allow-remote") == 0


def _public_password_accounts(factory) -> tuple[str, str]:
    """A persona of this script, an account of seed_demo.py and a look-alike that neither made."""
    assert run(*CREATE) == 0
    demo = seed_demo.USERS[0].email
    with factory() as db:
        for email in (demo, "seed-someone@example.com"):
            db.add(
                User(
                    email=email,
                    password_hash=hash_password(seed_demo.SEED_PASSWORD),
                    display_name="Seed",
                )
            )
        db.commit()
    return script.fake_person_email(script.FAKE_PEOPLE[0].name), demo


def test_reset_passwords_changes_only_the_accounts_of_both_scripts(
    database, as_remote, monkeypatch, capsys
):
    with monkeypatch.context() as local:
        local.setattr(seed_demo, "_is_local", lambda url: True)
        persona, demo = _public_password_accounts(database)
    others = (ORGANIZER, PARTICIPANT, OTHER, "seed-someone@example.com")
    before = {email: user(database, email).password_hash for email in others}
    counts = table_counts(database)
    monkeypatch.setenv("SEED_DEMO_PASSWORD", OWN_PASSWORD)
    capsys.readouterr()

    assert run("--reset-passwords", "--allow-remote") == 0

    out = capsys.readouterr().out
    assert "3 seed account(s)" in out and persona in out and demo in out
    assert OWN_PASSWORD not in out
    for email in (persona, demo):
        account = user(database, email)
        assert verify_password(OWN_PASSWORD, account.password_hash)
        assert account.sessions_valid_from == NOW  # signed in before: signed out
    for email in others:
        account = user(database, email)
        assert account.password_hash == before[email]
        assert account.sessions_valid_from is None
    assert table_counts(database) == counts


def test_reset_passwords_dry_run_writes_nothing(database, capsys):
    persona, _ = _public_password_accounts(database)
    before = user(database, persona).password_hash
    capsys.readouterr()

    assert run("--reset-passwords", "--dry-run") == 0

    assert "[dry run] 3 seed account(s)" in capsys.readouterr().out
    account = user(database, persona)
    assert account.password_hash == before
    assert account.sessions_valid_from is None


@pytest.mark.parametrize("extra", [("--cleanup",), CREATE, ("--make-moderator", OTHER)])
def test_reset_passwords_is_an_action_of_its_own(monkeypatch, capsys, extra):
    monkeypatch.setattr(script, "create_engine", lambda *_, **__: pytest.fail("connected"))

    assert run("--reset-passwords", *extra) == 2
    assert "cannot be combined" in capsys.readouterr().out
