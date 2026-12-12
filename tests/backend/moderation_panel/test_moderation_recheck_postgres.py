"""PostgreSQL integration and concurrency tests for pending moderation rechecks (#112).

Verifies on real PostgreSQL:
- `ON CONFLICT DO NOTHING` upsert in `DbPendingModerationStore`
- Two concurrent `recheck_pending` workers racing on the same harmful item produce a single
  moderation case (DR-10) and a single author notification, with zero deadlocks
- Concurrent `recheck_pending` + `update_listing` / `update_profile` never deadlocks and never
  overwrites the newly edited safe text with an old `under_review` decision

Skipped unless `TEST_DATABASE_URL` points to PostgreSQL.
"""

import os
import threading
import uuid

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.api.deps import get_text_classifier
from app.models.base import Base
from app.models.embedding import CategoryEmbedding, ListingEmbedding
from app.models.listing import Listing, ModerationStatus
from app.models.moderation import ModerationCaseRecord, PendingModerationCheck
from app.models.notification import Notification
from app.models.user import BioStatus, User
from app.moderation import ModerationCategory
from app.services import moderation_recheck

from .conftest import API, LISTINGS, joined, new_listing, posted, queue
from .test_moderation_recheck import (
    HIDDEN_HARM_BIO,
    HIDDEN_HARM_LISTING,
    HIDDEN_HARM_MESSAGE,
    SAFE_TEXT,
    ToggleClassifier,
)

DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="TEST_DATABASE_URL is not set")
WAIT = 10


@pytest.fixture
def postgres():
    admin = create_engine(DATABASE_URL)
    if admin.dialect.name != "postgresql":
        admin.dispose()
        pytest.skip("TEST_DATABASE_URL is not a PostgreSQL database")
    schema = f"test_mod_recheck_{uuid.uuid4().hex[:12]}"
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


def test_postgres_pending_upsert_recheck_and_sources(
    client, people, moderator, session_factory, clock
):
    clf = ToggleClassifier(
        {
            HIDDEN_HARM_LISTING: ModerationCategory.HARASSMENT_OR_HATE,
            HIDDEN_HARM_MESSAGE: ModerationCategory.HARASSMENT_OR_HATE,
            HIDDEN_HARM_BIO: ModerationCategory.SEXUAL,
        },
        unavailable=True,
        status=503,
    )
    client.app.dependency_overrides[get_text_classifier] = lambda: clf

    organizer = people.add("Ece")
    member = people.add("Ali")
    listing = new_listing(client, organizer, joinMode="open", description="İlk metin")
    # Second edit while unavailable exercises PostgreSQL ON CONFLICT DO NOTHING (single row).
    assert (
        client.patch(
            f"{LISTINGS}/{listing['id']}",
            json={"description": HIDDEN_HARM_LISTING},
            headers=organizer,
        ).status_code
        == 200
    )
    joined(client, member, listing["id"])
    message = posted(client, member, listing["id"], HIDDEN_HARM_MESSAGE)
    assert (
        client.patch(f"{API}/users/me", json={"bio": HIDDEN_HARM_BIO}, headers=member).status_code
        == 200
    )

    with session_factory() as db:
        rows = db.scalars(select(PendingModerationCheck)).all()
    assert len(rows) == 3

    clf.unavailable = False
    clock.advance(minutes=1)
    with session_factory() as db:
        checked = moderation_recheck.recheck_pending(db, clf, clock.now())
    assert checked == 3

    with session_factory() as db:
        assert db.scalars(select(PendingModerationCheck)).all() == []

    items = {item["subject"]["id"]: item for item in queue(client, moderator)}
    assert items[listing["id"]]["source"] == "gemini_recheck"
    assert items[message["id"]]["source"] == "gemini_recheck"
    member_id = client.get(f"{API}/users/me", headers=member).json()["id"]
    assert items[member_id]["source"] == "gemini_recheck"


def test_postgres_concurrent_rechecks_claim_atomically_and_call_gemini_once(
    client, people, session_factory, clock
):
    """PR #124 review #3 + P2: two concurrent workers rechecking the same harmful listing on
    PostgreSQL must atomically claim the row before calling Gemini so only one worker calls
    Gemini (zero duplicate quota burn), creating a single case (DR-10) and single notification."""
    clf = ToggleClassifier(
        {HIDDEN_HARM_LISTING: ModerationCategory.HARASSMENT_OR_HATE}, unavailable=True
    )
    client.app.dependency_overrides[get_text_classifier] = lambda: clf
    organizer = people.add("Ece")
    listing = new_listing(client, organizer, description=HIDDEN_HARM_LISTING)

    worker1_in_classify = threading.Event()
    worker2_finished = threading.Event()
    classify_calls: list[str] = []
    calls_lock = threading.Lock()
    results: list[int] = []
    errors: list[BaseException] = []

    class PausedWorker1Classifier:
        def classify(self, text: str) -> ModerationCategory:
            with calls_lock:
                classify_calls.append(text)
            worker1_in_classify.set()
            assert worker2_finished.wait(timeout=WAIT)
            return ModerationCategory.HARASSMENT_OR_HATE

    class Worker2Classifier:
        def classify(self, text: str) -> ModerationCategory:  # pragma: no cover
            with calls_lock:
                classify_calls.append(text)
            return ModerationCategory.HARASSMENT_OR_HATE

    def run_worker1() -> None:
        try:
            with session_factory() as db:
                results.append(
                    moderation_recheck.recheck_pending(db, PausedWorker1Classifier(), clock.now())
                )
        except BaseException as exc:  # pragma: no cover - surfaced by assertion below
            errors.append(exc)

    def run_worker2() -> None:
        try:
            assert worker1_in_classify.wait(timeout=WAIT)
            with session_factory() as db:
                results.append(
                    moderation_recheck.recheck_pending(db, Worker2Classifier(), clock.now())
                )
        except BaseException as exc:  # pragma: no cover - surfaced by assertion below
            errors.append(exc)
        finally:
            worker2_finished.set()

    t1 = threading.Thread(target=run_worker1)
    t2 = threading.Thread(target=run_worker2)
    t1.start()
    t2.start()
    t1.join(timeout=WAIT)
    t2.join(timeout=WAIT)
    assert not t1.is_alive() and not t2.is_alive()

    assert errors == []
    assert sorted(results) == [0, 1]
    # Atomic claim before external I/O guarantees Gemini was called only ONCE across both workers.
    assert len(classify_calls) == 1
    with session_factory() as db:
        cases = db.scalars(
            select(ModerationCaseRecord).where(
                ModerationCaseRecord.content_id == uuid.UUID(listing["id"])
            )
        ).all()
        notices = db.scalars(
            select(Notification).where(Notification.type == "content_under_review")
        ).all()
        assert len(cases) == 1
        assert len(notices) == 1
        assert db.scalars(select(PendingModerationCheck)).all() == []


def test_postgres_recheck_does_not_overwrite_concurrent_listing_edit(
    client, people, session_factory, clock
):
    """PR #124 review #3: while recheck classifies the old harmful listing text, the organizer
    edits the listing to safe text. Recheck must lock the listing, see the new text, and leave
    it visible without deadlocking."""
    clf = ToggleClassifier(unavailable=True)
    client.app.dependency_overrides[get_text_classifier] = lambda: clf
    organizer = people.add("Ece")
    listing = new_listing(client, organizer, description=HIDDEN_HARM_LISTING)

    recheck_classified = threading.Event()
    edit_done = threading.Event()
    errors: list[BaseException] = []

    class PausedRecheckClassifier:
        def classify(self, _text: str) -> ModerationCategory:
            recheck_classified.set()
            assert edit_done.wait(timeout=WAIT)
            return ModerationCategory.HARASSMENT_OR_HATE

    def run_recheck_worker() -> None:
        try:
            with session_factory() as db:
                moderation_recheck.recheck_pending(db, PausedRecheckClassifier(), clock.now())
        except BaseException as exc:  # pragma: no cover
            errors.append(exc)

    t = threading.Thread(target=run_recheck_worker)
    t.start()
    assert recheck_classified.wait(timeout=WAIT)

    # Organizer edits the listing while Gemini is still down (keyword-safe -> stays pending).
    response = client.patch(
        f"{LISTINGS}/{listing['id']}", json={"description": SAFE_TEXT}, headers=organizer
    )
    assert response.status_code == 200, response.text
    edit_done.set()
    t.join(timeout=WAIT)
    assert not t.is_alive()

    assert errors == []
    with session_factory() as db:
        stored = db.get(Listing, uuid.UUID(listing["id"]))
        assert stored.description == SAFE_TEXT
        assert stored.moderation_status is ModerationStatus.VISIBLE
        # Pending row kept so the next run classifies the edited text.
        assert len(db.scalars(select(PendingModerationCheck)).all()) == 1
        assert db.scalars(select(ModerationCaseRecord)).all() == []


def test_postgres_recheck_does_not_overwrite_concurrent_profile_bio_edit(
    client, people, session_factory, clock
):
    """PR #124 review #3: while recheck classifies the old harmful bio, the user updates their
    bio to safe text (classified by Gemini). Recheck must lock the user row FOR NO KEY UPDATE,
    see the new text / cleared pending row, and leave bio_status visible without deadlocking."""
    clf = ToggleClassifier(unavailable=True)
    client.app.dependency_overrides[get_text_classifier] = lambda: clf
    author = people.add("Ali")
    author_id = uuid.UUID(client.get(f"{API}/users/me", headers=author).json()["id"])
    assert (
        client.patch(f"{API}/users/me", json={"bio": HIDDEN_HARM_BIO}, headers=author).status_code
        == 200
    )

    recheck_classified = threading.Event()
    edit_done = threading.Event()
    errors: list[BaseException] = []

    class PausedRecheckClassifier:
        def classify(self, _text: str) -> ModerationCategory:
            recheck_classified.set()
            assert edit_done.wait(timeout=WAIT)
            return ModerationCategory.SEXUAL

    def run_recheck_worker() -> None:
        try:
            with session_factory() as db:
                moderation_recheck.recheck_pending(db, PausedRecheckClassifier(), clock.now())
        except BaseException as exc:  # pragma: no cover
            errors.append(exc)

    t = threading.Thread(target=run_recheck_worker)
    t.start()
    assert recheck_classified.wait(timeout=WAIT)

    # Gemini recovers for the user's edit: safe bio saved and pending row cleared.
    clf.unavailable = False
    response = client.patch(f"{API}/users/me", json={"bio": SAFE_TEXT}, headers=author)
    assert response.status_code == 200, response.text
    edit_done.set()
    t.join(timeout=WAIT)
    assert not t.is_alive()

    assert errors == []
    with session_factory() as db:
        user = db.get(User, author_id)
        assert user.bio == SAFE_TEXT
        assert user.bio_status is BioStatus.VISIBLE
        assert db.scalars(select(PendingModerationCheck)).all() == []
        assert db.scalars(select(ModerationCaseRecord)).all() == []


def test_postgres_concurrent_listing_patches_reverify_combined_text(
    client, people, session_factory
):
    """PR #124 P1 #2 on real PostgreSQL: PATCH A edits title while PATCH B concurrently edits
    description to harmful text via keyword fallback. PATCH A must detect the changed text under
    FOR NO KEY UPDATE, re-classify the combined text, and flag the listing without deadlocking."""
    from app.moderation import ModerationService
    from app.schemas.listing import ListingUpdateRequest
    from app.services import listing_service
    from app.services.moderation_store import (
        DbKeywordStore,
        DbModerationQueue,
        DbPendingModerationStore,
    )

    client.app.dependency_overrides[get_text_classifier] = lambda: ToggleClassifier(
        unavailable=False
    )
    organizer = people.add("Ece")
    organizer_id = uuid.UUID(client.get(f"{API}/users/me", headers=organizer).json()["id"])
    listing = new_listing(client, organizer, title="İlk Başlık", description=SAFE_TEXT)
    listing_id = uuid.UUID(listing["id"])

    patch_a_in_classify = threading.Event()
    patch_b_committed = threading.Event()
    patch_a_calls: list[str] = []
    errors: list[BaseException] = []

    class PausedPatchAClassifier:
        def classify(self, text: str) -> ModerationCategory:
            patch_a_calls.append(text)
            if len(patch_a_calls) == 1:
                patch_a_in_classify.set()
                assert patch_b_committed.wait(timeout=WAIT)
                return ModerationCategory.SAFE
            if HIDDEN_HARM_LISTING in text:
                return ModerationCategory.HARASSMENT_OR_HATE
            return ModerationCategory.SAFE

    def run_patch_a() -> None:
        try:
            with session_factory() as db:
                user = db.get(User, organizer_id)
                mod = ModerationService(
                    PausedPatchAClassifier(),
                    DbKeywordStore(db),
                    DbModerationQueue(db),
                    DbPendingModerationStore(db),
                )
                listing_service.update_listing(
                    db, listing_id, user, ListingUpdateRequest(title="Yeni Başlık"), mod
                )
        except BaseException as exc:  # pragma: no cover
            errors.append(exc)

    def run_patch_b() -> None:
        try:
            assert patch_a_in_classify.wait(timeout=WAIT)
            with session_factory() as db:
                user = db.get(User, organizer_id)
                mod = ModerationService(
                    ToggleClassifier(unavailable=True, status=503),
                    DbKeywordStore(db),
                    DbModerationQueue(db),
                    DbPendingModerationStore(db),
                )
                listing_service.update_listing(
                    db,
                    listing_id,
                    user,
                    ListingUpdateRequest(description=HIDDEN_HARM_LISTING),
                    mod,
                )
        except BaseException as exc:  # pragma: no cover
            errors.append(exc)
        finally:
            patch_b_committed.set()

    t_a = threading.Thread(target=run_patch_a)
    t_b = threading.Thread(target=run_patch_b)
    t_a.start()
    t_b.start()
    t_a.join(timeout=WAIT)
    t_b.join(timeout=WAIT)
    assert not t_a.is_alive() and not t_b.is_alive()

    assert errors == []
    assert len(patch_a_calls) == 2
    assert HIDDEN_HARM_LISTING in patch_a_calls[1]
    with session_factory() as db:
        stored = db.get(Listing, listing_id)
        assert stored.title == "Yeni Başlık"
        assert stored.description == HIDDEN_HARM_LISTING
        assert stored.moderation_status is ModerationStatus.UNDER_REVIEW
        assert len(db.scalars(select(ModerationCaseRecord)).all()) == 1
        assert db.scalars(select(PendingModerationCheck)).all() == []
