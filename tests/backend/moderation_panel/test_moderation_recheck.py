"""AI moderation recheck of content published via keyword fallback (#112; PO decision, 9 Dec 2026).

PO decision (publish first, recheck later): while Gemini is unreachable (timeout, 429, 5xx,
invalid answer, or no API key), content checked by the keyword list and judged "safe" is
published right away and queued in `pending_moderation_checks` (one row per content). A
background step in `jobs.run_once` sends up to N waiting items to Gemini once it answers,
using the current text and skipping deleted content. Flagged items follow the direct-flag path:
FR-45 visibility, moderation case with `source="gemini_recheck"`, and author notification.
"""

import logging
import re
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import event, select
from sqlalchemy.dialects import postgresql

from app.api.deps import get_text_classifier
from app.models.listing import Listing
from app.models.moderation import PendingModerationCheck
from app.moderation import (
    CheckSource,
    ClassifierUnavailable,
    ModerationCategory,
    fallback_check_count,
    reset_fallback_check_count,
)
from app.services import jobs, listing_embeddings, moderation_recheck

from .conftest import (
    API,
    LISTINGS,
    PASSWORD,
    board,
    decide,
    joined,
    new_listing,
    notification_types,
    posted,
    queue,
    read,
    report,
)

ME = f"{API}/users/me"
# Harmful texts that do not hit the keyword list; only Gemini catches them.
HIDDEN_HARM_LISTING = "Seni etkinlikte bir daha görürsem fena olur, haberin olsun."
HIDDEN_HARM_MESSAGE = "Etkinliğe gelmeyen o kızın telefon numarası 0555 000 00 01, arayın."
HIDDEN_HARM_BIO = "Özelden fotoğraflarını atarsan seni listede ilk sıraya alırım."
SAFE_TEXT = "Cumartesi sabah 9'da Belgrad Ormanı'nda yürüyüş yapıyoruz."


class ToggleClassifier:
    """Fake classifier that can switch between unavailable (with optional HTTP status) and live."""

    def __init__(
        self,
        answers: dict[str, ModerationCategory] | None = None,
        *,
        default: ModerationCategory = ModerationCategory.SAFE,
        unavailable: bool = True,
        status: int | None = 503,
    ) -> None:
        self.answers = answers or {}
        self.default = default
        self.unavailable = unavailable
        self.status = status
        self.calls: list[str] = []

    def classify(self, text: str) -> ModerationCategory:
        self.calls.append(text)
        if self.unavailable:
            raise ClassifierUnavailable("service down", status=self.status)
        for fragment, category in self.answers.items():
            if fragment in text:
                return category
        return self.default


class _NoPush:
    def send(self, messages):  # pragma: no cover
        return []


def pending_rows(session_factory) -> list[tuple[str, uuid.UUID]]:
    with session_factory() as db:
        rows = db.scalars(
            select(PendingModerationCheck).order_by(
                PendingModerationCheck.created_at,
                PendingModerationCheck.content_type,
                PendingModerationCheck.content_id,
            )
        ).all()
        return [(r.content_type, r.content_id) for r in rows]


def notifications(client, headers) -> list[dict]:
    return client.get(f"{API}/notifications", headers=headers).json()["items"]


def use_classifier(client, classifier) -> None:
    client.app.dependency_overrides[get_text_classifier] = lambda: classifier


def run_recheck(
    session_factory, classifier, clock, backoff=None, *, limit: int = moderation_recheck.BATCH_SIZE
) -> int:
    with session_factory() as db:
        return moderation_recheck.recheck_pending(db, classifier, clock.now(), backoff, limit=limit)


@pytest.fixture(autouse=True)
def _reset_fallback_counter():
    reset_fallback_check_count()
    yield
    reset_fallback_check_count()


# ───────── 1. Pending record on every unavailability cause ─────────


@pytest.mark.parametrize(
    "setup_classifier",
    [
        lambda: ToggleClassifier(unavailable=True, status=None),  # timeout / bad JSON
        lambda: ToggleClassifier(unavailable=True, status=429),  # quota
        lambda: ToggleClassifier(unavailable=True, status=503),  # 5xx
    ],
    ids=["timeout_or_invalid", "http_429", "http_503"],
)
def test_unavailable_classifier_publishes_keyword_safe_listing_and_queues_recheck(
    client, people, session_factory, setup_classifier
):
    use_classifier(client, setup_classifier())
    organizer = people.add("Ece")

    item = new_listing(client, organizer, description=HIDDEN_HARM_LISTING)

    # PO decision (9 Dec 2026): publish immediately, queue for AI recheck.
    assert item["moderationStatus"] == "visible"
    assert item["status"] == "open"
    assert pending_rows(session_factory) == [("listing", uuid.UUID(item["id"]))]


def test_no_api_key_mode_does_not_queue_pending_rechecks(client, people, session_factory):
    """PR #124 review #2: when GEMINI_API_KEY is unset (classifier is None), keyword-safe
    listings, board messages and bios are published without filling pending_moderation_checks."""
    use_classifier(client, None)
    organizer = people.add("Ece")
    member = people.add("Ali")

    listing = new_listing(client, organizer, joinMode="open", description=HIDDEN_HARM_LISTING)
    joined(client, member, listing["id"])
    posted(client, member, listing["id"], HIDDEN_HARM_MESSAGE)
    assert client.patch(ME, json={"bio": HIDDEN_HARM_BIO}, headers=member).status_code == 200

    assert pending_rows(session_factory) == []


def test_request_path_does_not_run_count_on_pending_checks(client, people, session_factory):
    """PR #124 review #2: the request path must never run SELECT COUNT(*) on
    pending_moderation_checks; pending count is logged only by the background step."""
    clf = ToggleClassifier(unavailable=True, status=503)
    use_classifier(client, clf)
    organizer = people.add("Ece")

    count_queries: list[str] = []

    def track_sql(_conn, _cursor, statement, _params, _ctx, _executemany):
        lowered = statement.lower()
        if "count(" in lowered and "pending_moderation_checks" in lowered:
            count_queries.append(statement)

    engine = session_factory.kw["bind"]
    event.listen(engine, "before_cursor_execute", track_sql)
    try:
        new_listing(client, organizer, description=SAFE_TEXT)
        new_listing(client, organizer, description="Salak olan gelmesin.")
    finally:
        event.remove(engine, "before_cursor_execute", track_sql)

    assert count_queries == []


def test_keyword_flagged_content_is_not_queued_for_recheck_and_records_source(
    client, people, moderator, session_factory
):
    use_classifier(client, ToggleClassifier(unavailable=True, status=503))
    organizer = people.add("Ece")

    item = new_listing(client, organizer, description="Salak olan gelmesin.")

    assert item["moderationStatus"] == "under_review"
    assert pending_rows(session_factory) == []
    [case] = queue(client, moderator)
    assert case["kind"] == "flagged_content"
    assert case["source"] == CheckSource.KEYWORD_FALLBACK.value


# ───────── 2. Recheck for listing, board message, and bio ─────────


def test_listing_recheck_flags_hides_queues_case_and_notifies(
    client, people, moderator, session_factory, clock
):
    clf = ToggleClassifier(
        {HIDDEN_HARM_LISTING: ModerationCategory.HARASSMENT_OR_HATE}, unavailable=True
    )
    use_classifier(client, clf)
    organizer = people.add("Ece")
    viewer = people.add("Ali")

    listing = new_listing(client, organizer, description=HIDDEN_HARM_LISTING)
    assert client.get(f"{LISTINGS}/{listing['id']}", headers=viewer).status_code == 200
    assert queue(client, moderator) == []

    # Gemini comes back.
    clf.unavailable = False
    clock.advance(minutes=1)
    assert run_recheck(session_factory, clf, clock) == 1

    assert pending_rows(session_factory) == []
    # FR-45: hidden from other users and discovery, visible to organizer as under_review.
    assert client.get(f"{LISTINGS}/{listing['id']}", headers=viewer).status_code == 404
    own = client.get(f"{LISTINGS}/{listing['id']}", headers=organizer).json()
    assert own["status"] == "under_review"
    assert own["moderationStatus"] == "under_review"
    # Moderation case carries gemini_recheck source.
    [case] = queue(client, moderator)
    assert case["kind"] == "flagged_content"
    assert case["reason"] == "harassment_or_hate"
    assert case["source"] == "gemini_recheck"
    assert case["subject"]["id"] == listing["id"]
    # Author notified like a direct flag.
    assert "content_under_review" in notification_types(client, organizer)


def test_listing_with_approved_participants_stays_visible_to_them_on_recheck(
    client, people, moderator, session_factory, clock
):
    """FR-45 / US-28-S7: a listing with approved participants stays accessible to them."""
    clf = ToggleClassifier(
        {HIDDEN_HARM_LISTING: ModerationCategory.HARASSMENT_OR_HATE}, unavailable=True
    )
    use_classifier(client, clf)
    organizer = people.add("Ece")
    member = people.add("Ali")
    stranger = people.add("Veli")

    listing = new_listing(client, organizer, joinMode="open", description=HIDDEN_HARM_LISTING)
    joined(client, member, listing["id"])

    clf.unavailable = False
    clock.advance(minutes=1)
    assert run_recheck(session_factory, clf, clock) == 1

    assert client.get(f"{LISTINGS}/{listing['id']}", headers=stranger).status_code == 404
    assert client.get(f"{LISTINGS}/{listing['id']}", headers=member).status_code == 200
    assert client.get(f"{LISTINGS}/{listing['id']}", headers=organizer).status_code == 200


def test_safe_listing_recheck_clears_pending_and_keeps_visible(
    client, people, moderator, session_factory, clock
):
    clf = ToggleClassifier(unavailable=True)
    use_classifier(client, clf)
    organizer = people.add("Ece")
    viewer = people.add("Ali")

    listing = new_listing(client, organizer, description=SAFE_TEXT)
    assert pending_rows(session_factory) == [("listing", uuid.UUID(listing["id"]))]

    clf.unavailable = False
    clock.advance(minutes=1)
    assert run_recheck(session_factory, clf, clock) == 1

    assert pending_rows(session_factory) == []
    assert client.get(f"{LISTINGS}/{listing['id']}", headers=viewer).status_code == 200
    assert queue(client, moderator) == []
    assert notification_types(client, organizer) == []


def test_board_message_recheck_flags_hides_queues_case_and_notifies(
    client, people, moderator, session_factory, clock
):
    clf = ToggleClassifier(
        {HIDDEN_HARM_MESSAGE: ModerationCategory.HARASSMENT_OR_HATE}, unavailable=True
    )
    use_classifier(client, clf)
    organizer = people.add("Ece")
    member = people.add("Ali")

    # Create listing while Gemini works (safe), then Gemini goes down for the message.
    clf.unavailable = False
    listing = new_listing(client, organizer, joinMode="open")
    joined(client, member, listing["id"])

    clf.unavailable = True
    posted_at = clock.now().isoformat()
    message = posted(client, member, listing["id"], HIDDEN_HARM_MESSAGE)
    assert message["moderationStatus"] == "visible"
    assert read(client, organizer, listing["id"])["items"][0]["body"] == HIDDEN_HARM_MESSAGE
    assert pending_rows(session_factory) == [("message", uuid.UUID(message["id"]))]

    # Gemini answers again.
    clf.unavailable = False
    clock.advance(minutes=1)
    assert run_recheck(session_factory, clf, clock) == 1

    assert pending_rows(session_factory) == []
    # Other member no longer sees body; author still sees body; changedSince sees update.
    org_msg = read(client, organizer, listing["id"])["items"][0]
    assert org_msg["moderationStatus"] == "under_review"
    assert org_msg["body"] is None
    author_msg = read(client, member, listing["id"])["items"][0]
    assert author_msg["body"] == HIDDEN_HARM_MESSAGE
    changed = read(client, organizer, listing["id"], changedSince=posted_at)["items"]
    assert [m["id"] for m in changed] == [message["id"]]
    # Case + source + notification.
    [case] = queue(client, moderator)
    assert case["kind"] == "flagged_content"
    assert case["subject"]["type"] == "message"
    assert case["subject"]["id"] == message["id"]
    assert case["reason"] == "harassment_or_hate"
    assert case["source"] == "gemini_recheck"
    assert [
        n["title"] for n in notifications(client, member) if n["type"] == "content_under_review"
    ] == ["Your message is under review"]


def test_recheck_uses_fresh_clock_per_item_so_mid_run_poller_sees_hidden_message(
    client, people, session_factory, clock
):
    """PR #124 review #1: if a recheck run starts at T0, item 1 takes 20s (a client polls at
    T0+20s and sends since=T0+20s on its next poll), and item 2 is flagged at T0+40s, item 2's
    updated_at must reflect T0+40s (fresh clock.now()), not the start-of-run T0."""
    clf = ToggleClassifier(unavailable=False)
    use_classifier(client, clf)
    organizer = people.add("Ece")
    member = people.add("Ali")
    listing = new_listing(client, organizer, joinMode="open")
    joined(client, member, listing["id"])

    clf.unavailable = True
    posted(client, member, listing["id"], "İlk normal mesaj")
    clock.advance(seconds=1)
    hidden = posted(client, member, listing["id"], HIDDEN_HARM_MESSAGE)
    clock.advance(seconds=1)

    polled_since: list[str] = []

    class SlowClassifier:
        def __init__(self) -> None:
            self.n = 0

        def classify(self, text: str) -> ModerationCategory:
            self.n += 1
            clock.advance(seconds=20)
            if self.n == 1:
                # Client polls at T0+20s and will pass this timestamp as changedSince next time.
                polled_since.append(clock.now().isoformat())
                return ModerationCategory.SAFE
            return ModerationCategory.HARASSMENT_OR_HATE

    assert run_recheck(session_factory, SlowClassifier(), clock) == 2

    changed = read(client, organizer, listing["id"], changedSince=polled_since[0])["items"]
    assert [m["id"] for m in changed] == [hidden["id"]]
    assert changed[0]["moderationStatus"] == "under_review"
    assert changed[0]["body"] is None


def test_bio_recheck_flags_hides_queues_case_and_notifies(
    client, people, moderator, session_factory, clock
):
    clf = ToggleClassifier({HIDDEN_HARM_BIO: ModerationCategory.SEXUAL}, unavailable=True)
    use_classifier(client, clf)
    author = people.add("Ali")
    viewer = people.add("Veli")
    author_id = client.get(ME, headers=author).json()["id"]

    res = client.patch(ME, json={"bio": HIDDEN_HARM_BIO}, headers=author)
    assert res.status_code == 200
    assert res.json()["bioStatus"] == "visible"
    assert client.get(f"{API}/users/{author_id}", headers=viewer).json()["bio"] == HIDDEN_HARM_BIO
    assert pending_rows(session_factory) == [("bio", uuid.UUID(author_id))]

    # Gemini comes back.
    clf.unavailable = False
    clock.advance(minutes=1)
    assert run_recheck(session_factory, clf, clock) == 1

    assert pending_rows(session_factory) == []
    me = client.get(ME, headers=author).json()
    assert me["bio"] == HIDDEN_HARM_BIO
    assert me["bioStatus"] == "under_review"
    assert client.get(f"{API}/users/{author_id}", headers=viewer).json()["bio"] is None
    [case] = queue(client, moderator)
    assert case["kind"] == "flagged_content"
    assert case["subject"]["type"] == "bio"
    assert case["subject"]["id"] == author_id
    assert case["reason"] == "sexual"
    assert case["source"] == "gemini_recheck"
    assert [
        n["title"] for n in notifications(client, author) if n["type"] == "content_under_review"
    ] == ["Your bio is under review"]


# ───────── 3. Single pending record, edits, and deletions ─────────


def test_edited_listing_keeps_single_pending_record_and_checks_current_text(
    client, people, moderator, session_factory, clock
):
    clf = ToggleClassifier(
        {HIDDEN_HARM_LISTING: ModerationCategory.HARASSMENT_OR_HATE}, unavailable=True
    )
    use_classifier(client, clf)
    organizer = people.add("Ece")

    listing = new_listing(client, organizer, description=HIDDEN_HARM_LISTING)
    # Edit while Gemini is still down: now safe text.
    response = client.patch(
        f"{LISTINGS}/{listing['id']}", json={"description": SAFE_TEXT}, headers=organizer
    )
    assert response.status_code == 200
    assert len(pending_rows(session_factory)) == 1

    clf.calls.clear()
    clf.unavailable = False
    clock.advance(minutes=1)
    assert run_recheck(session_factory, clf, clock) == 1

    assert len(clf.calls) == 1
    assert SAFE_TEXT in clf.calls[0]
    assert HIDDEN_HARM_LISTING not in clf.calls[0]
    assert pending_rows(session_factory) == []
    assert queue(client, moderator) == []


def test_edit_when_gemini_is_available_clears_stale_pending_record(
    client, people, session_factory, clock
):
    clf = ToggleClassifier(unavailable=True)
    use_classifier(client, clf)
    organizer = people.add("Ece")

    listing = new_listing(client, organizer, description=SAFE_TEXT)
    assert len(pending_rows(session_factory)) == 1

    # Gemini comes back and handles the edit directly.
    clf.unavailable = False
    response = client.patch(
        f"{LISTINGS}/{listing['id']}",
        json={"description": "Pazar günü Polonezköy'e bisiklet turu."},
        headers=organizer,
    )
    assert response.status_code == 200
    assert pending_rows(session_factory) == []

    clf.calls.clear()
    assert run_recheck(session_factory, clf, clock) == 0
    assert clf.calls == []


def test_edited_bio_keeps_single_pending_record_and_checks_latest_bio(
    client, people, moderator, session_factory, clock
):
    clf = ToggleClassifier({HIDDEN_HARM_BIO: ModerationCategory.SEXUAL}, unavailable=True)
    use_classifier(client, clf)
    author = people.add("Ali")

    client.patch(ME, json={"bio": SAFE_TEXT}, headers=author)
    client.patch(ME, json={"bio": HIDDEN_HARM_BIO}, headers=author)
    assert len(pending_rows(session_factory)) == 1

    clf.calls.clear()
    clf.unavailable = False
    clock.advance(minutes=1)
    assert run_recheck(session_factory, clf, clock) == 1

    assert clf.calls == [HIDDEN_HARM_BIO]
    assert client.get(ME, headers=author).json()["bioStatus"] == "under_review"
    assert queue(client, moderator)[0]["source"] == "gemini_recheck"


def test_deleted_message_bio_and_listing_are_skipped_without_calling_gemini(
    client, people, session_factory, clock
):
    clf = ToggleClassifier(unavailable=True)
    use_classifier(client, clf)
    organizer = people.add("Ece")
    bio_user = people.add("Ali")
    deleted_account = people.add("Veli")

    listing = new_listing(client, organizer, joinMode="open")
    message = posted(client, organizer, listing["id"], HIDDEN_HARM_MESSAGE)
    client.patch(ME, json={"bio": HIDDEN_HARM_BIO}, headers=bio_user)
    client.patch(ME, json={"bio": HIDDEN_HARM_BIO}, headers=deleted_account)
    assert len(pending_rows(session_factory)) == 4

    # Delete message, clear bio, delete account, and hard-delete listing.
    assert (
        client.delete(f"{board(listing['id'])}/{message['id']}", headers=organizer).status_code
        == 204
    )
    assert client.patch(ME, json={"bio": None}, headers=bio_user).status_code == 200
    assert (
        client.request(
            "DELETE", ME, json={"password": PASSWORD}, headers=deleted_account
        ).status_code
        == 204
    )
    with session_factory() as db:
        row = db.get(Listing, uuid.UUID(listing["id"]))
        db.delete(row)
        db.commit()

    clf.calls.clear()
    clf.unavailable = False
    clock.advance(minutes=1)
    assert run_recheck(session_factory, clf, clock) == 0
    assert clf.calls == []
    assert pending_rows(session_factory) == []


def test_concurrent_edit_during_recheck_is_not_dropped(client, people, session_factory, clock):
    """If the author edits a pending listing while Gemini classifies the old text, the pending
    row stays so the next run classifies the new text."""
    organizer = people.add("Ece")
    use_classifier(client, ToggleClassifier(unavailable=True))
    listing = new_listing(client, organizer, description=SAFE_TEXT)

    class EditingClassifier:
        def __init__(self) -> None:
            self.calls: list[str] = []
            self._edited = False

        def classify(self, text: str) -> ModerationCategory:
            self.calls.append(text)
            if not self._edited:
                self._edited = True
                # Author edits listing while Gemini is still down for request path.
                client.patch(
                    f"{LISTINGS}/{listing['id']}",
                    json={"description": HIDDEN_HARM_LISTING},
                    headers=organizer,
                )
                return ModerationCategory.SAFE
            return (
                ModerationCategory.HARASSMENT_OR_HATE
                if HIDDEN_HARM_LISTING in text
                else ModerationCategory.SAFE
            )

    clf = EditingClassifier()
    clock.advance(minutes=1)
    run_recheck(session_factory, clf, clock)
    # Pending row was NOT deleted because the text changed mid-check.
    assert len(pending_rows(session_factory)) == 1

    clock.advance(minutes=1)
    assert run_recheck(session_factory, clf, clock) == 1
    assert pending_rows(session_factory) == []
    assert (
        client.get(f"{LISTINGS}/{listing['id']}", headers=organizer).json()["moderationStatus"]
        == "under_review"
    )


# ───────── 4. Source field in QueueItem ─────────


def test_queue_item_reports_source_for_flagged_content_and_null_for_other_kinds(
    client, people, moderator, session_factory, clock
):
    organizer = people.add("Ece")
    reporter = people.add("Ali")

    # 1. Direct Gemini flag
    use_classifier(
        client, ToggleClassifier({"direct-spam": ModerationCategory.SPAM}, unavailable=False)
    )
    direct = new_listing(client, organizer, description="direct-spam content here")

    # 2. Keyword fallback flag
    use_classifier(client, ToggleClassifier(unavailable=True))
    kw = new_listing(client, organizer, description="Salak olan gelmesin.")

    # 3. Gemini recheck flag
    recheck_clf = ToggleClassifier(
        {HIDDEN_HARM_LISTING: ModerationCategory.DANGEROUS}, unavailable=True
    )
    use_classifier(client, recheck_clf)
    rechecked = new_listing(client, organizer, description=HIDDEN_HARM_LISTING)

    # 4. User report (non-flagged_content)
    clean_clf = ToggleClassifier(unavailable=False)
    use_classifier(client, clean_clf)
    reported = new_listing(client, organizer, description=SAFE_TEXT)
    assert report(client, reporter, "listing", reported["id"], "fake_listing").status_code == 201

    recheck_clf.unavailable = False
    clock.advance(minutes=1)
    assert run_recheck(session_factory, recheck_clf, clock) == 1

    items = {item["subject"]["id"]: item for item in queue(client, moderator)}
    assert items[direct["id"]]["source"] == "gemini"
    assert items[kw["id"]]["source"] == "keyword_fallback"
    assert items[rechecked["id"]]["source"] == "gemini_recheck"
    assert items[reported["id"]]["source"] is None

    # Decision endpoint also returns QueueItem with source preserved.
    decided = decide(client, moderator, items[rechecked["id"]]["id"], "restore", "Yanlış alarm.")
    assert decided.status_code == 200
    assert decided.json()["source"] == "gemini_recheck"


# ───────── 5. Batch limit, Backoff, jobs.run_once, and observability logs ─────────


def test_recheck_processes_at_most_limit_per_run(client, people, session_factory, clock):
    clf = ToggleClassifier(unavailable=True)
    use_classifier(client, clf)
    organizer = people.add("Ece")
    member = people.add("Ali")

    clf.unavailable = False
    listing = new_listing(client, organizer, joinMode="open")
    joined(client, member, listing["id"])

    clf.unavailable = True
    for i in range(5):
        posted(client, member, listing["id"], f"Mesaj {i}")
    assert len(pending_rows(session_factory)) == 5

    clf.calls.clear()
    clf.unavailable = False
    assert moderation_recheck.BATCH_SIZE == 50
    assert run_recheck(session_factory, clf, clock, limit=2) == 2
    assert len(pending_rows(session_factory)) == 3
    assert run_recheck(session_factory, clf, clock, limit=2) == 2
    assert len(pending_rows(session_factory)) == 1
    assert run_recheck(session_factory, clf, clock, limit=2) == 1
    assert pending_rows(session_factory) == []


def test_recheck_stops_when_time_budget_is_reached(client, people, session_factory, clock):
    """PR #124 small note 1: cap total run duration (default 60s) so slow Gemini responses do not
    starve reminders and push retries in jobs.run_once; remaining items stay for the next run."""
    clf = ToggleClassifier(unavailable=False)
    use_classifier(client, clf)
    organizer = people.add("Ece")
    member = people.add("Ali")
    listing = new_listing(client, organizer, joinMode="open")
    joined(client, member, listing["id"])

    clf.unavailable = True
    for i in range(5):
        posted(client, member, listing["id"], f"Mesaj {i}")
    assert len(pending_rows(session_factory)) == 5

    now_monotonic = [0.0]

    class SlowSafeClassifier:
        def classify(self, text: str) -> ModerationCategory:
            now_monotonic[0] += 35.0
            return ModerationCategory.SAFE

    assert moderation_recheck.MAX_RUN_SECONDS == 60.0
    with session_factory() as db:
        checked = moderation_recheck.recheck_pending(
            db,
            SlowSafeClassifier(),
            clock.now(),
            max_seconds=60.0,
            monotonic=lambda: now_monotonic[0],
        )
    # 1st call starts at 0s -> ends 35s (< 60s); 2nd starts at 35s -> ends 70s (>= 60s) -> stops.
    assert checked == 2
    assert len(pending_rows(session_factory)) == 3


def test_recheck_locks_pending_with_skip_locked_and_targets_for_no_key_update(
    client, people, session_factory, clock
):
    """PR #124 review #3: pending rows use FOR UPDATE SKIP LOCKED and target rows (listing,
    message, user) are locked with FOR NO KEY UPDATE OF <table> before re-verifying and flagging."""
    clf = ToggleClassifier(
        {
            HIDDEN_HARM_LISTING: ModerationCategory.HARASSMENT_OR_HATE,
            HIDDEN_HARM_MESSAGE: ModerationCategory.HARASSMENT_OR_HATE,
            HIDDEN_HARM_BIO: ModerationCategory.SEXUAL,
        },
        unavailable=True,
    )
    use_classifier(client, clf)
    organizer = people.add("Ece")
    member = people.add("Ali")

    listing = new_listing(client, organizer, joinMode="open", description=HIDDEN_HARM_LISTING)
    joined(client, member, listing["id"])
    posted(client, member, listing["id"], HIDDEN_HARM_MESSAGE)
    client.patch(ME, json={"bio": HIDDEN_HARM_BIO}, headers=member)

    lock_clause = re.compile(
        r"FOR (?:NO KEY UPDATE|UPDATE|KEY SHARE|SHARE)(?: OF [\w, ]+)?(?: SKIP LOCKED)?$"
    )
    recorded_locks: list[tuple[str, str]] = []

    def record(state) -> None:
        if state.is_select:
            sql = str(state.statement.compile(dialect=postgresql.dialect()))
            if match := lock_clause.search(sql):
                table = "pending_moderation_checks" if "pending_moderation_checks" in sql else sql
                recorded_locks.append((table, match.group()))

    clf.unavailable = False
    event.listen(session_factory, "do_orm_execute", record)
    try:
        assert run_recheck(session_factory, clf, clock) == 3
    finally:
        event.remove(session_factory, "do_orm_execute", record)

    clauses = [clause for _, clause in recorded_locks]
    assert "FOR UPDATE SKIP LOCKED" in clauses
    assert "FOR NO KEY UPDATE OF listings" in clauses
    assert "FOR NO KEY UPDATE OF board_messages" in clauses
    assert "FOR NO KEY UPDATE OF users" in clauses
    # In the commit phase, each target row is locked BEFORE its pending row (canonical lock order).
    target_indices = [
        i for i, (_, c) in enumerate(recorded_locks) if c.startswith("FOR NO KEY UPDATE OF ")
    ]
    for idx in target_indices:
        assert recorded_locks[idx + 1] == ("pending_moderation_checks", "FOR UPDATE SKIP LOCKED")


def test_recheck_backoff_on_failures_and_429_and_reset_on_success(
    client, people, session_factory, clock
):
    clf = ToggleClassifier(unavailable=True, status=503)
    use_classifier(client, clf)
    organizer = people.add("Ece")
    new_listing(client, organizer, description=SAFE_TEXT)
    backoff = listing_embeddings.Backoff()

    tried = []
    for run_number in range(1, 20):
        before = len(clf.calls)
        run_recheck(session_factory, clf, clock, backoff)
        if len(clf.calls) > before:
            tried.append(run_number)

    # 1, 2, 4, 8 skipped runs -> tried on 1, 3, 6, 11.
    assert tried == [1, 3, 6, 11]
    assert len(pending_rows(session_factory)) == 1

    # Service recovers on run 20 -> resets backoff.
    clf.unavailable = False
    assert run_recheck(session_factory, clf, clock, backoff) == 1
    assert (backoff.failures, backoff.runs_to_skip) == (0, 0)
    assert pending_rows(session_factory) == []

    # Quota error (HTTP 429) waits 10x longer (10, 20, ... skipped runs).
    clf.unavailable, clf.status = True, 429
    new_listing(client, organizer, description=SAFE_TEXT)
    tried_429 = []
    for run_number in range(1, 40):
        before = len(clf.calls)
        run_recheck(session_factory, clf, clock, backoff)
        if len(clf.calls) > before:
            tried_429.append(run_number)
    assert tried_429 == [1, 12, 33]


def test_jobs_run_once_runs_moderation_recheck_and_backoff_isolates_other_jobs(
    client, people, session_factory, monkeypatch
):
    from app.services import notification_service, participation_service

    clf = ToggleClassifier(
        {HIDDEN_HARM_LISTING: ModerationCategory.HARASSMENT_OR_HATE}, unavailable=True, status=503
    )
    use_classifier(client, clf)
    organizer = people.add("Ece")
    listing = new_listing(client, organizer, description=HIDDEN_HARM_LISTING)

    monkeypatch.setattr(jobs, "SessionLocal", session_factory)
    ran: list[str] = []
    monkeypatch.setattr(
        participation_service, "refresh_due_listings", lambda db, now: ran.append("listings")
    )
    monkeypatch.setattr(notification_service, "send_reminders", lambda db, now: ran.append("rem"))
    monkeypatch.setattr(
        notification_service, "deliver_pending_pushes", lambda db, sender, now: ran.append("push")
    )
    backoff = listing_embeddings.Backoff()

    # Without classifier: skipped cleanly, pending stays.
    jobs.run_once(_NoPush())
    assert len(pending_rows(session_factory)) == 1

    # With unavailable classifier: backoff skips runs 2, 4, 5 while other jobs run every time.
    ran.clear()
    clf.calls.clear()
    tried = []
    for number in range(1, 7):
        before = len(clf.calls)
        jobs.run_once(_NoPush(), classifier=clf, moderation_backoff=backoff)
        if len(clf.calls) > before:
            tried.append(number)
    assert ran == ["listings", "rem", "push"] * 6
    assert tried == [1, 3, 6]

    # When classifier answers on the next allowed run (after 4 skipped runs: 7..10, run 11),
    # the listing is flagged.
    clf.unavailable = False
    for _ in range(5):
        jobs.run_once(_NoPush(), classifier=clf, moderation_backoff=backoff)
    assert pending_rows(session_factory) == []
    assert (
        client.get(f"{LISTINGS}/{listing['id']}", headers=organizer).json()["moderationStatus"]
        == "under_review"
    )


def test_observability_logs_fallback_and_pending_counts_without_personal_data(
    client, people, session_factory, clock, caplog
):
    clf = ToggleClassifier(unavailable=True, status=503)
    use_classifier(client, clf)
    organizer = people.add("EceOzelIsim")
    secret_text = "GizliYürüyüşMetni12345"

    with caplog.at_level(logging.INFO, logger="app"):
        new_listing(client, organizer, title="Yürüyüş", description=secret_text)
        new_listing(client, organizer, title="Yürüyüş 2", description="Salak olan gelmesin.")

    assert fallback_check_count() == 2
    fallback_logs = [
        r.getMessage() for r in caplog.records if "keyword fallback" in r.getMessage().lower()
    ]
    assert len(fallback_logs) == 2
    assert any("total=1" in msg and "pending=" not in msg for msg in fallback_logs)
    assert any("total=2" in msg and "pending=" not in msg for msg in fallback_logs)

    caplog.clear()
    clf.unavailable = False
    clock.advance(minutes=1)
    with caplog.at_level(logging.INFO, logger="app.services.moderation_recheck"):
        assert run_recheck(session_factory, clf, clock) == 1

    recheck_logs = [
        r.getMessage() for r in caplog.records if "moderation recheck" in r.getMessage()
    ]
    assert any("checked=1" in msg and "pending=0" in msg for msg in recheck_logs)
    # NFR-05: no user text, name, or email in any log record.
    for record in caplog.records:
        msg = record.getMessage()
        assert secret_text not in msg
        assert "EceOzelIsim" not in msg
        assert "@example.com" not in msg


# ───────── 6. Concurrent update_listing text race & atomic recheck claim (#124) ─────────


@pytest.mark.parametrize("gemini_up_on_retry", [True, False], ids=["gemini_up", "gemini_down"])
def test_update_listing_reclassifies_when_concurrent_patch_changes_another_text_field(
    client, people, moderator, session_factory, gemini_up_on_retry
):
    """PR #124 P1 #2: PATCH A edits title while PATCH B concurrently edits description to harmful
    text while Gemini is unavailable. PATCH A must detect that the locked combined text differs
    from what it classified and re-verify the new text instead of writing a stale SAFE decision
    that deletes PATCH B's pending recheck."""
    organizer = people.add("Ece")
    use_classifier(client, ToggleClassifier(unavailable=False))
    listing = new_listing(client, organizer, title="İlk Başlık", description=SAFE_TEXT)

    class RacingClassifier:
        def __init__(self) -> None:
            self.calls: list[str] = []
            self._raced = False

        def classify(self, text: str) -> ModerationCategory:
            self.calls.append(text)
            if not self._raced:
                self._raced = True
                # Simulate concurrent PATCH B editing description while Gemini is unavailable.
                use_classifier(client, ToggleClassifier(unavailable=True, status=503))
                res = client.patch(
                    f"{LISTINGS}/{listing['id']}",
                    json={"description": HIDDEN_HARM_LISTING},
                    headers=organizer,
                )
                assert res.status_code == 200
                assert pending_rows(session_factory) == [("listing", uuid.UUID(listing["id"]))]
                # Restore classifier for PATCH A's retry (it uses the same moderation instance).
                use_classifier(client, self)
                return ModerationCategory.SAFE
            if not gemini_up_on_retry:
                raise ClassifierUnavailable("still down", status=503)
            if HIDDEN_HARM_LISTING in text:
                return ModerationCategory.HARASSMENT_OR_HATE
            return ModerationCategory.SAFE

    racing = RacingClassifier()
    use_classifier(client, racing)

    response = client.patch(
        f"{LISTINGS}/{listing['id']}", json={"title": "Yeni Başlık"}, headers=organizer
    )
    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Yeni Başlık"
    assert body["description"] == HIDDEN_HARM_LISTING
    assert len(racing.calls) == 2
    assert HIDDEN_HARM_LISTING in racing.calls[1]

    if gemini_up_on_retry:
        assert body["moderationStatus"] == "under_review"
        assert pending_rows(session_factory) == []
        assert len(queue(client, moderator)) == 1
    else:
        assert body["moderationStatus"] == "visible"
        # Pending recheck for the combined text MUST NOT be deleted by PATCH A's stale SAFE.
        assert pending_rows(session_factory) == [("listing", uuid.UUID(listing["id"]))]
        assert queue(client, moderator) == []


def test_update_listing_no_net_text_change_after_concurrent_patch_keeps_pending_check(
    client, people, session_factory
):
    """PR #124 P1 #2: if PATCH A classified 'T2 + safe' as SAFE, while PATCH B already committed
    'T2 + harmful' via keyword fallback, PATCH A makes zero net change to the locked text and
    must NOT call record() with its stale SAFE decision or clear PATCH B's pending row."""
    organizer = people.add("Ece")
    use_classifier(client, ToggleClassifier(unavailable=False))
    listing = new_listing(client, organizer, title="Başlık 1", description=SAFE_TEXT)

    class RacingClassifier:
        def __init__(self) -> None:
            self.calls: list[str] = []

        def classify(self, text: str) -> ModerationCategory:
            self.calls.append(text)
            use_classifier(client, ToggleClassifier(unavailable=True, status=503))
            res = client.patch(
                f"{LISTINGS}/{listing['id']}",
                json={"title": "Başlık 2", "description": HIDDEN_HARM_LISTING},
                headers=organizer,
            )
            assert res.status_code == 200
            use_classifier(client, self)
            return ModerationCategory.SAFE

    racing = RacingClassifier()
    use_classifier(client, racing)

    response = client.patch(
        f"{LISTINGS}/{listing['id']}", json={"title": "Başlık 2"}, headers=organizer
    )
    assert response.status_code == 200
    assert response.json()["title"] == "Başlık 2"
    assert response.json()["description"] == HIDDEN_HARM_LISTING
    # Stale SAFE for "Başlık 2 + safe" must NOT wipe the pending row for "Başlık 2 + harmful".
    assert pending_rows(session_factory) == [("listing", uuid.UUID(listing["id"]))]


def test_update_listing_classifies_when_unchanged_field_becomes_changed_under_lock(
    client, people, moderator, monkeypatch
):
    """PR #124 P1 #2: PATCH A sends the listing's current title (appearing unchanged before lock),
    but PATCH B changes title and description before PATCH A acquires the lock. PATCH A now
    changes the locked text and must classify the new combined text before saving."""
    from app.services import listing_service

    organizer = people.add("Ece")
    clf = ToggleClassifier(
        {HIDDEN_HARM_LISTING: ModerationCategory.HARASSMENT_OR_HATE}, unavailable=False
    )
    use_classifier(client, clf)
    listing = new_listing(client, organizer, title="Başlık 1", description=SAFE_TEXT)

    orig_check_editable = listing_service._check_editable
    intervened = [False]

    def race_before_lock(item, now):
        orig_check_editable(item, now)
        if not intervened[0]:
            intervened[0] = True
            # Concurrent PATCH B writes Başlık 2 + harmful (keyword-safe while Gemini down).
            use_classifier(client, ToggleClassifier(unavailable=True, status=503))
            res = client.patch(
                f"{LISTINGS}/{listing['id']}",
                json={"title": "Başlık 2", "description": HIDDEN_HARM_LISTING},
                headers=organizer,
            )
            assert res.status_code == 200
            use_classifier(client, clf)

    monkeypatch.setattr(listing_service, "_check_editable", race_before_lock)
    clf.calls.clear()

    response = client.patch(
        f"{LISTINGS}/{listing['id']}", json={"title": "Başlık 1", "capacity": 12}, headers=organizer
    )
    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Başlık 1"
    assert body["description"] == HIDDEN_HARM_LISTING
    assert body["moderationStatus"] == "under_review"
    assert len(clf.calls) == 1
    assert "Başlık 1" in clf.calls[0] and HIDDEN_HARM_LISTING in clf.calls[0]
    assert len(queue(client, moderator)) == 1


def test_recheck_claims_item_atomically_so_second_worker_skips_it(
    client, people, session_factory, clock
):
    """PR #124 P2: while worker 1 is mid-Gemini call on a pending item, worker 2 must not claim
    the same item or consume Gemini quota on it."""
    use_classifier(client, ToggleClassifier(unavailable=True))
    organizer = people.add("Ece")
    listing = new_listing(client, organizer, description=HIDDEN_HARM_LISTING)

    worker2_calls: list[str] = []
    worker2_checked: list[int] = []
    seen_claim_until: list[object] = []

    class Worker2Classifier:
        def classify(self, text: str) -> ModerationCategory:
            worker2_calls.append(text)
            return ModerationCategory.HARASSMENT_OR_HATE

    class Worker1Classifier:
        def __init__(self) -> None:
            self.calls: list[str] = []

        def classify(self, text: str) -> ModerationCategory:
            self.calls.append(text)
            with session_factory() as check_db:
                row = check_db.get(PendingModerationCheck, ("listing", uuid.UUID(listing["id"])))
                seen_claim_until.append(row.claimed_until if row else None)
            # Worker 2 runs while worker 1 is still waiting on Gemini.
            worker2_checked.append(run_recheck(session_factory, Worker2Classifier(), clock))
            return ModerationCategory.HARASSMENT_OR_HATE

    w1 = Worker1Classifier()
    assert run_recheck(session_factory, w1, clock) == 1
    assert len(w1.calls) == 1
    assert worker2_checked == [0]
    assert worker2_calls == []
    assert seen_claim_until == [
        clock.now() + timedelta(seconds=moderation_recheck.CLAIM_LEASE_SECONDS)
    ]
    assert pending_rows(session_factory) == []


def test_recheck_releases_claim_on_unavailable_and_reclaims_after_lease_expiry(
    client, people, session_factory, clock
):
    """PR #124 P2: ClassifierUnavailable clears the claim immediately for prompt retry; if a
    worker crashes leaving claimed_until set, another worker reclaims once the lease expires."""
    use_classifier(client, ToggleClassifier(unavailable=True))
    organizer = people.add("Ece")
    listing = new_listing(client, organizer, description=SAFE_TEXT)
    key = ("listing", uuid.UUID(listing["id"]))

    # 1. ClassifierUnavailable releases claimed_until immediately.
    failing = ToggleClassifier(unavailable=True, status=503)
    assert run_recheck(session_factory, failing, clock) == 0
    with session_factory() as db:
        row = db.get(PendingModerationCheck, key)
        assert row is not None and row.claimed_until is None

    # 2. Simulate a crashed worker holding a 120s lease.
    with session_factory() as db:
        row = db.get(PendingModerationCheck, key)
        row.claimed_until = clock.now() + timedelta(seconds=moderation_recheck.CLAIM_LEASE_SECONDS)
        db.commit()

    live = ToggleClassifier(unavailable=False)
    clock.advance(seconds=60)
    assert run_recheck(session_factory, live, clock) == 0
    assert live.calls == []

    # Lease expires at +120s -> reclaimed and checked.
    clock.advance(seconds=60)
    assert run_recheck(session_factory, live, clock) == 1
    assert len(live.calls) == 1
    assert pending_rows(session_factory) == []


def test_edit_clears_active_claim_so_new_text_is_rechecked_promptly(
    client, people, session_factory, clock
):
    """PR #124 P2: if a pending item has an active lease (e.g. from a crashed worker) and the
    author edits the listing while Gemini is unavailable, DbPendingModerationStore.add clears
    claimed_until so the next recheck run inspects the new text immediately."""
    use_classifier(client, ToggleClassifier(unavailable=True))
    organizer = people.add("Ece")
    listing = new_listing(client, organizer, description=SAFE_TEXT)
    key = ("listing", uuid.UUID(listing["id"]))

    with session_factory() as db:
        row = db.get(PendingModerationCheck, key)
        row.claimed_until = clock.now() + timedelta(seconds=moderation_recheck.CLAIM_LEASE_SECONDS)
        db.commit()

    res = client.patch(
        f"{LISTINGS}/{listing['id']}", json={"description": HIDDEN_HARM_LISTING}, headers=organizer
    )
    assert res.status_code == 200
    with session_factory() as db:
        row = db.get(PendingModerationCheck, key)
        assert row is not None and row.claimed_until is None

    live = ToggleClassifier(
        {HIDDEN_HARM_LISTING: ModerationCategory.HARASSMENT_OR_HATE}, unavailable=False
    )
    assert run_recheck(session_factory, live, clock) == 1
    assert pending_rows(session_factory) == []
    assert (
        client.get(f"{LISTINGS}/{listing['id']}", headers=organizer).json()["moderationStatus"]
        == "under_review"
    )
