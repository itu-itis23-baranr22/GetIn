"""The user row lock of account deletion and profile edits on PostgreSQL (#83 review).

Both lock the user row FOR NO KEY UPDATE (see services/profile_service.update_profile):
- A board post locks the listing row, then writes a notification for every participant; the
  foreign key check of each notification takes FOR KEY SHARE on that participant's row. Deletion
  locks the user row first, then the rows of the listings it withdraws from. With FOR UPDATE the
  two waited for each other (deadlock); FOR NO KEY UPDATE does not conflict with FOR KEY SHARE.
- An account deletion and a profile edit of the same user still wait for each other, so neither
  writes over the other (FR-06.1).

SQLite has no row locks, so these tests run only when TEST_DATABASE_URL points to a PostgreSQL
database (e.g. postgresql+psycopg://getin:getin@localhost:5432/getin). Each test creates a schema
of its own there and drops it afterwards. One transaction stops at a fixed point while it holds
its locks until the other one finishes or waits for a lock, so the result does not depend on
timing.
"""

import os
import threading
import time
import uuid
from collections.abc import Callable

import pytest
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401  (tabloların metadata'ya kaydolması için)
from app.core.errors import ApiError
from app.core.security import TokenClaims, decode_access_token
from app.models.base import Base
from app.models.embedding import CategoryEmbedding, ListingEmbedding
from app.models.message import BoardMessage
from app.models.user import User
from app.moderation import ModerationService
from app.schemas.user import UpdateProfileRequest
from app.services import account_service, board_service, participation_service, profile_service
from app.services.moderation_store import DbKeywordStore, DbModerationQueue

from ..auth.conftest import PASSWORD
from ..listings.conftest import HIKING
from ..participation import conftest as participation_fixtures
from ..participation.conftest import act, joined, new_listing

people = participation_fixtures.people

DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="TEST_DATABASE_URL is not set")

# Upper bound (seconds) for every wait; a test that reaches it has already failed.
WAIT = 10
EDIT = {
    "photoUrl": "https://example.com/new.jpg",
    "interests": [{"categoryId": str(HIKING), "experienceLevel": "advanced"}],
}


@pytest.fixture
def postgres():
    """The TEST_DATABASE_URL database, restricted to a new schema with the tables created."""
    admin = create_engine(DATABASE_URL)
    if admin.dialect.name != "postgresql":
        admin.dispose()
        pytest.skip("TEST_DATABASE_URL is not a PostgreSQL database")
    schema = f"test_user_row_lock_{uuid.uuid4().hex[:12]}"
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    # lock_timeout: a lock wait that the test does not expect fails instead of hanging.
    engine = create_engine(
        DATABASE_URL,
        connect_args={"options": f"-c search_path={schema} -c lock_timeout={WAIT}s"},
    )
    try:
        # The embedding tables (#35) need the pgvector type, which lives outside this schema and
        # is not on its search_path; nothing in these tests uses them.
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
    """Replaces the SQLite database of the API fixtures (client, people) with PostgreSQL."""
    return sessionmaker(bind=postgres, expire_on_commit=False)


def wait_until(condition: Callable[[], bool]) -> bool:
    deadline = time.monotonic() + WAIT
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.01)
    return False


class Worker(threading.Thread):
    """Runs `action(db)` in a session of its own, like a request, and keeps its error."""

    def __init__(self, sessions: sessionmaker, action: Callable[[Session], None]) -> None:
        super().__init__(daemon=True)
        self._sessions = sessions
        self._action = action
        self.pid: int | None = None  # its PostgreSQL backend
        self.error: Exception | None = None
        self.done = threading.Event()

    def run(self) -> None:
        try:
            with self._sessions() as db:
                self.pid = db.scalar(text("SELECT pg_backend_pid()"))
                self._action(db)
        except Exception as error:
            self.error = error
        finally:
            self.done.set()

    def waits_for_a_lock(self, engine: Engine) -> bool:
        if self.pid is None:
            return False
        with engine.connect() as connection:
            event_type = connection.scalar(
                text("SELECT wait_event_type FROM pg_stat_activity WHERE pid = :pid"),
                {"pid": self.pid},
            )
        return event_type == "Lock"


class Hold:
    """Each call of `module.name` first waits until `until()` is true (at most WAIT seconds); the
    calling transaction keeps the locks it already holds meanwhile."""

    def __init__(self, monkeypatch, module, name: str, until: Callable[[], bool]) -> None:
        self.reached = threading.Event()
        self.condition_met = False
        original = getattr(module, name)

        def held(*args, **kwargs):
            self.reached.set()
            self.condition_met = wait_until(until)
            return original(*args, **kwargs)

        monkeypatch.setattr(module, name, held)


def run(first: Worker, hold: Hold, second: Worker) -> None:
    """`first` runs until the hold, then `second` starts; both must finish."""
    first.start()
    assert hold.reached.wait(WAIT), first.error
    second.start()
    for worker in (first, second):
        worker.join(3 * WAIT)
        assert not worker.is_alive()


def claims_of(headers: dict[str, str]) -> TokenClaims:
    claims = decode_access_token(headers["Authorization"].removeprefix("Bearer "))
    assert claims is not None
    return claims


def deleting(headers: dict[str, str]) -> Callable[[Session], None]:
    """What DELETE /users/me does."""
    claims = claims_of(headers)

    def action(db: Session) -> None:
        user = db.get(User, claims.user_id)
        account_service.delete_account(db, user, PASSWORD, claims)

    return action


def moderation_for(db: Session) -> ModerationService:
    """What deps.get_moderation_service gives when no AI service is set up (keywords only)."""
    return ModerationService(None, DbKeywordStore(db), DbModerationQueue(db))


def editing_profile(user_id: uuid.UUID) -> Callable[[Session], None]:
    """What PATCH /users/me does with EDIT."""

    def action(db: Session) -> None:
        user = db.get(User, user_id)
        data = UpdateProfileRequest.model_validate(EDIT)
        profile_service.update_profile(db, user, data, moderation_for(db))

    return action


def posting(listing_id: str, author_id: uuid.UUID) -> Callable[[Session], None]:
    """What POST /listings/{id}/messages does."""

    def action(db: Session) -> None:
        author = db.get(User, author_id)
        board_service.post_message(
            db,
            uuid.UUID(listing_id),
            author,
            "Yarın 08.00'de girişte buluşuyoruz.",
            moderation_for(db),
        )

    return action


def stored_user(session_factory, user_id: uuid.UUID) -> User:
    with session_factory() as db:
        user = db.get(User, user_id)
        user.interests  # noqa: B018  (loaded before the session closes)
        return user


def test_deletion_and_board_post_on_a_joined_listing_do_not_deadlock(
    client, people, postgres, session_factory, monkeypatch
):
    """An approved participant deletes their account while the organizer writes on the board of
    the same listing (#83 review)."""
    organizer = people.add("Ece")
    participant = people.add("Mert")
    listing_id = new_listing(client, organizer)["id"]
    request = joined(client, participant, listing_id)
    assert act(client, organizer, request["id"], "approve").status_code == 200

    post = Worker(session_factory, posting(listing_id, claims_of(organizer).user_id))
    deletion = Worker(session_factory, deleting(participant))
    # The deletion has locked the user row; it locks the listing row only after the post has
    # finished or waits for a lock (with FOR UPDATE: the participant's row).
    hold = Hold(
        monkeypatch,
        participation_service,
        "withdraw_all_for_user",
        lambda: post.done.is_set() or post.waits_for_a_lock(postgres),
    )

    run(deletion, hold, post)

    assert deletion.error is None, repr(deletion.error)
    assert post.error is None, repr(post.error)
    assert stored_user(session_factory, claims_of(participant).user_id).is_deleted
    with session_factory() as db:
        assert db.scalar(select(func.count()).select_from(BoardMessage)) == 1


def test_deletion_waits_for_a_profile_edit_that_holds_the_user_row(
    client, people, postgres, session_factory, monkeypatch
):
    """The edit locked the row first: the deletion waits, then deletes the edited data too."""
    headers = people.add("Mert")
    user_id = claims_of(headers).user_id
    edit = Worker(session_factory, editing_profile(user_id))
    deletion = Worker(session_factory, deleting(headers))
    hold = Hold(
        monkeypatch,
        profile_service,
        "_replace_interests",
        lambda: deletion.waits_for_a_lock(postgres),
    )

    run(edit, hold, deletion)

    assert hold.condition_met, "the deletion did not wait for the profile edit's row lock"
    assert edit.error is None, repr(edit.error)
    assert deletion.error is None, repr(deletion.error)
    user = stored_user(session_factory, user_id)
    assert user.is_deleted
    assert (user.photo_url, user.interests) == (None, [])


def test_profile_edit_waits_for_a_deletion_that_holds_the_user_row(
    client, people, postgres, session_factory, monkeypatch
):
    """The reverse order: the deletion locked the row first, the edit waits and gets 401."""
    headers = people.add("Mert")
    user_id = claims_of(headers).user_id
    deletion = Worker(session_factory, deleting(headers))
    edit = Worker(session_factory, editing_profile(user_id))
    hold = Hold(
        monkeypatch,
        participation_service,
        "withdraw_all_for_user",
        lambda: edit.waits_for_a_lock(postgres),
    )

    run(deletion, hold, edit)

    assert hold.condition_met, "the profile edit did not wait for the deletion's row lock"
    assert deletion.error is None, repr(deletion.error)
    assert isinstance(edit.error, ApiError), repr(edit.error)
    assert edit.error.status == 401
    user = stored_user(session_factory, user_id)
    assert user.is_deleted
    assert (user.photo_url, user.interests) == (None, [])
