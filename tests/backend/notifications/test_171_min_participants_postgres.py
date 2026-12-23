"""#171 on real PostgreSQL: two job runs at the same time cancel a listing once and notify once.

Skipped unless `TEST_DATABASE_URL` points to PostgreSQL.
"""

import os
import threading
import uuid

import pytest
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.core import clock as app_clock
from app.models.base import Base
from app.models.embedding import CategoryEmbedding, ListingEmbedding
from app.models.listing import Listing, ListingStatus
from app.models.notification import Notification
from app.services import min_participants

from .conftest import joined, new_listing, starts_in

DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="TEST_DATABASE_URL is not set")
WAIT = 10


@pytest.fixture
def postgres():
    admin = create_engine(DATABASE_URL)
    if admin.dialect.name != "postgresql":
        admin.dispose()
        pytest.skip("TEST_DATABASE_URL is not a PostgreSQL database")
    schema = f"test_min_participants_{uuid.uuid4().hex[:12]}"
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = create_engine(
        DATABASE_URL,
        connect_args={"options": f"-c search_path={schema} -c lock_timeout={WAIT}s"},
    )
    try:
        skipped = {ListingEmbedding.__table__, CategoryEmbedding.__table__}
        Base.metadata.create_all(
            engine, tables=[table for table in Base.metadata.sorted_tables if table not in skipped]
        )
        yield engine
    finally:
        engine.dispose()
        with admin.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


@pytest.fixture
def session_factory(postgres):
    return sessionmaker(bind=postgres, expire_on_commit=False)


def _run_together(session_factory, count: int = 2) -> list:
    barrier = threading.Barrier(count)
    results, errors = [], []

    def worker():
        try:
            with session_factory() as db:
                barrier.wait(WAIT)
                results.append(min_participants.process_due(db, app_clock.now()))
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(WAIT * 3)
    assert errors == []
    return results


def _notifications(session_factory, type_: str) -> int:
    with session_factory() as db:
        return db.scalar(select(func.count()).where(Notification.type == type_))


def test_two_runs_cancel_once(client, people, clock, session_factory):
    organizer = people.add("Ece")
    item = new_listing(
        client,
        organizer,
        joinMode="open",
        capacity=6,
        minParticipants=4,
        startTime=starts_in(clock, hours=30),
    )
    joined(client, people.add("Ali"), item["id"])
    clock.advance(hours=27)

    assert sorted(_run_together(session_factory)) == [0, 1]

    with session_factory() as db:
        listing = db.get(Listing, uuid.UUID(item["id"]))
        assert listing.status is ListingStatus.CANCELLED and listing.cancelled_by_system
    # Ali ve organizatör.
    assert _notifications(session_factory, "listing_cancelled") == 2


def test_two_runs_warn_once(client, people, clock, session_factory):
    organizer = people.add("Ece")
    new_listing(
        client,
        organizer,
        joinMode="open",
        capacity=6,
        minParticipants=4,
        startTime=starts_in(clock, hours=30),
    )
    clock.advance(hours=7)

    assert _run_together(session_factory) == [0, 0]

    assert _notifications(session_factory, "participants_needed") == 1
