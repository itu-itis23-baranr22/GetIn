"""Embeddings are computed by the background job, never per request (DesignSpec 6.1; NFR-11).

Listings without an embedding, or whose text changed, are embedded in groups of at most 100;
category vectors are computed when they are missing. Only listing_text goes to the AI service:
category, title and description, no place or person (NFR-05.3).
"""

import hashlib
import logging
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.api.deps import get_text_classifier
from app.models.embedding import CategoryEmbedding, ListingEmbedding
from app.models.listing import Listing, ListingStatus, ModerationStatus
from app.moderation import ModerationCategory
from app.recommendations import listing_text
from app.services import jobs, listing_embeddings

from .conftest import API, CATEGORY_KEYS, FAKE_MODEL, FakeEmbedder, add_listing, axis, user


@pytest.fixture
def embedder():
    return FakeEmbedder()


def run(session_factory, embedder, clock) -> int:
    with session_factory() as db:
        return listing_embeddings.refresh(db, embedder, clock.now())


def stored(session_factory) -> dict:
    with session_factory() as db:
        return {row.listing_id: row for row in db.scalars(select(ListingEmbedding))}


def listing_texts(embedder) -> list[str]:
    """Texts of listing calls (category calls start with "Activity category")."""
    return [
        text for call in embedder.calls for text in call if not text.startswith("Activity category")
    ]


def edit(session_factory, listing_id, clock, **fields) -> None:
    clock.advance(minutes=5)
    with session_factory() as db:
        listing = db.get(Listing, listing_id)
        for name, value in fields.items():
            setattr(listing, name, value)
        listing.updated_at = clock.now()
        db.commit()


def test_new_listing_and_the_categories_are_embedded(
    session_factory, organizer_id, embedder, clock
):
    listing_id = add_listing(session_factory, organizer_id, "hiking", title="Belgrad yürüyüşü")

    assert run(session_factory, embedder, clock) == 1

    row = stored(session_factory)[listing_id]
    text = listing_text("Hiking", "Belgrad yürüyüşü", "Kolay tempolu bir etkinlik.")
    assert (row.model, row.embedding) == (FAKE_MODEL, axis("hiking"))
    assert row.text_hash == hashlib.sha256(text.encode()).hexdigest()
    assert listing_texts(embedder) == [text]
    with session_factory() as db:
        categories = db.scalars(select(CategoryEmbedding)).all()
    assert len(categories) == len(CATEGORY_KEYS)
    assert {row.model for row in categories} == {FAKE_MODEL}


def test_nothing_is_sent_again_when_nothing_changed(session_factory, organizer_id, embedder, clock):
    add_listing(session_factory, organizer_id)
    run(session_factory, embedder, clock)
    embedder.calls.clear()

    assert run(session_factory, embedder, clock) == 0
    assert embedder.calls == []


def test_changed_text_is_embedded_again(session_factory, organizer_id, embedder, clock):
    changed = add_listing(session_factory, organizer_id, "hiking", title="Belgrad yürüyüşü")
    add_listing(session_factory, organizer_id, "concert", title="Konser")
    run(session_factory, embedder, clock)
    embedder.calls.clear()

    edit(session_factory, changed, clock, title="Kutu oyunu gecesi")

    assert run(session_factory, embedder, clock) == 1
    assert listing_texts(embedder) == [
        listing_text("Hiking", "Kutu oyunu gecesi", "Kolay tempolu bir etkinlik.")
    ]


def test_category_change_changes_the_text(session_factory, organizer_id, embedder, clock):
    from app.models.category import category_id_for

    # A neutral title: the fake embedder reads the first category name it finds in the text.
    listing_id = add_listing(session_factory, organizer_id, "hiking", title="Hafta sonu")
    run(session_factory, embedder, clock)

    edit(session_factory, listing_id, clock, category_id=category_id_for("board_games"))
    run(session_factory, embedder, clock)

    assert stored(session_factory)[listing_id].embedding == axis("board_games")


def test_other_changes_do_not_call_the_ai_service(session_factory, organizer_id, embedder, clock):
    listing_id = add_listing(session_factory, organizer_id)
    run(session_factory, embedder, clock)
    embedder.calls.clear()

    edit(
        session_factory, listing_id, clock, capacity=12, start_time=clock.now() + timedelta(days=9)
    )

    assert run(session_factory, embedder, clock) == 0
    assert embedder.calls == []
    assert run(session_factory, embedder, clock) == 0  # and it is not checked again


class _JobDuringModeration:
    """The AI moderation of an edit takes seconds; `job` runs while it waits (once)."""

    def __init__(self, job) -> None:
        self.pending = [job]

    def classify(self, text: str) -> ModerationCategory:
        while self.pending:
            self.pending.pop()()
        return ModerationCategory.SAFE


def test_edit_that_commits_after_the_job_ran_during_its_moderation_is_embedded(
    client, session_factory, embedder, clock
):
    """#90 review: PATCH /listings takes its time before the AI moderation and stores it as
    updated_at when it commits. A job run meanwhile embeds the text before the edit; the stored
    embedding must not look newer than the edit, or the new text is never embedded."""
    headers, organizer = user(client, "organizer@example.com", name="Ece Organizatör")
    listing_id = add_listing(session_factory, organizer, "hiking", title="Belgrad yürüyüşü")
    clock.advance(minutes=10)  # a new listing, not embedded yet, is edited

    def job() -> None:
        clock.advance(seconds=5)  # while the AI service checks the new title
        run(session_factory, embedder, clock)

    client.app.dependency_overrides[get_text_classifier] = lambda: _JobDuringModeration(job)
    response = client.patch(
        f"{API}/listings/{listing_id}", json={"title": "Kutu oyunu gecesi"}, headers=headers
    )

    assert response.status_code == 200, response.text
    old, new = (
        listing_text("Hiking", title, "Kolay tempolu bir etkinlik.")
        for title in ("Belgrad yürüyüşü", "Kutu oyunu gecesi")
    )
    assert listing_texts(embedder) == [old]  # the job ran during the moderation

    embedder.calls.clear()
    assert run(session_factory, embedder, clock) == 1
    assert listing_texts(embedder) == [new]


def test_embeddings_of_another_model_are_replaced(session_factory, organizer_id, embedder, clock):
    listing_id = add_listing(session_factory, organizer_id, embedding=axis("concert"))
    # add_listing stored the embedding with FAKE_MODEL; an older model is outdated.
    with session_factory() as db:
        db.get(ListingEmbedding, listing_id).model = "old-model"
        db.commit()

    assert run(session_factory, embedder, clock) == 1
    assert stored(session_factory)[listing_id].embedding == axis("hiking")


def test_service_failure_leaves_the_listing_alone_and_is_retried(
    session_factory, organizer_id, embedder, clock, caplog
):
    listing_id = add_listing(session_factory, organizer_id, title="Belgrad yürüyüşü")
    embedder.unavailable = True

    with caplog.at_level(logging.WARNING, logger="app.services.listing_embeddings"):
        assert run(session_factory, embedder, clock) == 0

    assert stored(session_factory) == {}
    with session_factory() as db:
        assert db.get(Listing, listing_id).title == "Belgrad yürüyüşü"
    # Only identifiers are logged, never the listing text (NFR-05).
    assert all("Belgrad" not in record.getMessage() for record in caplog.records)

    embedder.unavailable = False
    assert run(session_factory, embedder, clock) == 1


def tried_runs(session_factory, embedder, clock, backoff, runs: range) -> list[int]:
    """The runs of `runs` in which the step called the AI service."""
    tried = []
    for number in runs:
        calls = len(embedder.calls)
        with session_factory() as db:
            listing_embeddings.refresh(db, embedder, clock.now(), backoff)
        if len(embedder.calls) > calls:
            tried.append(number)
    return tried


def test_after_failures_the_step_is_tried_less_often_and_a_success_resets_it(
    session_factory, organizer_id, embedder, clock
):
    """#90 review: the n-th failure in a row skips 2^(n-1) runs; a run without failure resets."""
    first = add_listing(session_factory, organizer_id, title="Belgrad yürüyüşü")
    embedder.unavailable = True
    backoff = listing_embeddings.Backoff()

    assert tried_runs(session_factory, embedder, clock, backoff, range(1, 20)) == [1, 3, 6, 11]
    assert stored(session_factory) == {}

    embedder.unavailable = False  # the service is back; run 20 is the next try
    assert tried_runs(session_factory, embedder, clock, backoff, range(20, 21)) == [20]
    assert first in stored(session_factory)
    assert (backoff.failures, backoff.runs_to_skip) == (0, 0)

    # A new failure starts again from one skipped run.
    add_listing(session_factory, organizer_id, title="Kutu oyunu gecesi")
    embedder.unavailable = True
    assert tried_runs(session_factory, embedder, clock, backoff, range(21, 25)) == [21, 23]


def test_skipped_runs_have_an_upper_limit(session_factory, organizer_id, embedder, clock):
    add_listing(session_factory, organizer_id)
    embedder.unavailable = True
    backoff = listing_embeddings.Backoff()

    tried = tried_runs(session_factory, embedder, clock, backoff, range(1, 120))

    # 1, 2, 4, 8, then at most 16 skipped runs (8 minutes at the default 30 s interval).
    assert tried == [1, 3, 6, 11, 20, 37, 54, 71, 88, 105]
    assert listing_embeddings.MAX_SKIPPED_RUNS == 16


def test_after_a_quota_error_the_step_waits_longer(session_factory, organizer_id, embedder, clock):
    """HTTP 429: ten times as many skipped runs (10, 20, ...; at most 120, an hour at 30 s), so
    the job does not keep using up the quota."""
    add_listing(session_factory, organizer_id)
    embedder.unavailable, embedder.status = True, 429
    backoff = listing_embeddings.Backoff()

    assert tried_runs(session_factory, embedder, clock, backoff, range(1, 40)) == [1, 12, 33]
    assert stored(session_factory) == {}


def test_backoff_skips_only_the_embedding_step(
    session_factory, organizer_id, embedder, monkeypatch
):
    """Listing refresh, reminders and pushes run in every run, also while embeddings wait."""
    from app.services import notification_service, participation_service

    add_listing(session_factory, organizer_id)
    monkeypatch.setattr(jobs, "SessionLocal", session_factory)
    ran: list[str] = []
    monkeypatch.setattr(
        participation_service, "refresh_due_listings", lambda db, now: ran.append("listings")
    )
    monkeypatch.setattr(notification_service, "send_reminders", lambda db, now: ran.append("rem"))
    monkeypatch.setattr(
        notification_service, "deliver_pending_pushes", lambda db, sender, now: ran.append("push")
    )
    embedder.unavailable = True
    backoff = listing_embeddings.Backoff()

    tried = []
    for number in range(1, 7):
        calls = len(embedder.calls)
        jobs.run_once(_NoPush(), embedder, backoff)
        if len(embedder.calls) > calls:
            tried.append(number)

    assert ran == ["listings", "rem", "push"] * 6
    assert tried == [1, 3, 6]


def test_at_most_100_listings_per_run(session_factory, organizer_id, embedder, clock):
    for n in range(150):
        add_listing(session_factory, organizer_id, title=f"Listing {n:03}")

    assert run(session_factory, embedder, clock) == 100
    assert max(len(call) for call in embedder.calls) == 100
    assert run(session_factory, embedder, clock) == 50
    assert len(stored(session_factory)) == 150


def test_nfr05_3_only_the_listing_text_is_sent(session_factory, organizer_id, embedder, clock):
    add_listing(
        session_factory,
        organizer_id,
        "hiking",
        title="Belgrad yürüyüşü",
        description="Sabah 9'da toplanıyoruz.",
        requirements="Yürüyüş ayakkabısı",
    )

    run(session_factory, embedder, clock)

    [text] = listing_texts(embedder)
    assert text == "Category: Hiking\nTitle: Belgrad yürüyüşü\nSabah 9'da toplanıyoruz."
    for private in ("Neşet Suyu", "Sarıyer", "41.17", "28.98", "Ece", "ayakkabı"):
        assert private not in text


@pytest.mark.parametrize(
    "fields",
    [
        {"moderation_status": ModerationStatus.UNDER_REVIEW},
        {"moderation_status": ModerationStatus.REMOVED},
        {"status": ListingStatus.DRAFT},
        {"status": ListingStatus.CANCELLED},
    ],
    ids=["under_review", "removed", "draft", "cancelled"],
)
def test_hidden_listings_are_not_sent(session_factory, organizer_id, embedder, clock, fields):
    add_listing(session_factory, organizer_id, **fields)

    assert run(session_factory, embedder, clock) == 0
    assert listing_texts(embedder) == []


def test_without_an_embedder_nothing_happens(session_factory, organizer_id, clock):
    add_listing(session_factory, organizer_id)

    assert run(session_factory, None, clock) == 0
    assert stored(session_factory) == {}


def test_embeddings_of_another_size_are_not_stored(session_factory, organizer_id, clock, caplog):
    add_listing(session_factory, organizer_id)
    embedder = FakeEmbedder()
    embedder.dimensions = 3072

    with caplog.at_level(logging.WARNING, logger="app.services.listing_embeddings"):
        assert run(session_factory, embedder, clock) == 0

    assert embedder.calls == []
    assert "3072" in caplog.text


def test_background_job_runs_the_embedding_step(
    session_factory, organizer_id, embedder, monkeypatch
):
    listing_id = add_listing(session_factory, organizer_id)
    monkeypatch.setattr(jobs, "SessionLocal", session_factory)

    jobs.run_once(_NoPush(), embedder=embedder)

    assert listing_id in stored(session_factory)


def test_background_job_without_an_embedder_skips_the_step(
    session_factory, organizer_id, monkeypatch
):
    add_listing(session_factory, organizer_id)
    monkeypatch.setattr(jobs, "SessionLocal", session_factory)

    jobs.run_once(_NoPush())

    assert stored(session_factory) == {}


class _NoPush:
    def send(self, messages):  # pragma: no cover - no pending pushes in these tests
        return []
