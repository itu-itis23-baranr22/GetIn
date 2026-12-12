"""Unit tests of the embedding client, the vector helpers, the fallbacks and time zones."""

import logging
import math
from datetime import timedelta, timezone
from types import SimpleNamespace

import pytest

from app.core.config import get_settings
from app.recommendations import (
    DEFAULT_CATEGORIES,
    Category,
    EmbeddingUnavailable,
    GeminiEmbedder,
    HistoryItem,
    RecommendationService,
    build_embedder,
    category_text,
    embed_categories,
    embed_listing,
    is_recommendable,
    listing_text,
)
from app.recommendations.embeddings import (
    DEFAULT_DIMENSIONS,
    DEFAULT_MODEL,
    DEFAULT_TIMEOUT_SECONDS,
)
from app.recommendations.vectors import cosine, mean, normalize

from .conftest import NOW, FakeEmbedder, listing, make_settings, user

# --- vectors ---------------------------------------------------------------------


def test_vector_helpers():
    assert normalize([3.0, 4.0]) == pytest.approx([0.6, 0.8])
    assert mean([[1.0, 0.0], [0.0, 1.0]]) == [0.5, 0.5]
    assert mean([]) is None
    assert cosine([1.0, 0.0], [0.0, 2.0]) == 0.0
    assert cosine([1.0, 1.0], [2.0, 2.0]) == pytest.approx(1.0)
    with pytest.raises(ValueError):
        normalize([0.0, 0.0])
    with pytest.raises(ValueError):
        cosine([1.0], [1.0, 0.0])


# --- listing text (NFR-05) -------------------------------------------------------


def test_listing_text_contains_no_location_and_is_limited():
    text = listing_text("Hiking", "  Belgrad Ormanı yürüyüşü ", "10 km, orta zorluk")
    assert text == "Category: Hiking\nTitle: Belgrad Ormanı yürüyüşü\n10 km, orta zorluk"
    assert len(listing_text("Hiking", "t", "x" * 5000)) == 2000


# --- Gemini embedder -------------------------------------------------------------


class _FakeModels:
    def __init__(self, dims=4, error=None, count=None, values=None):
        self.dims, self.error, self.count, self.values, self.calls = dims, error, count, values, []

    def embed_content(self, model, contents, config):
        self.calls.append(dict(model=model, contents=list(contents), config=config))
        if self.error:
            raise self.error
        n = len(contents) if self.count is None else self.count
        vals = self.values if self.values is not None else [3.0, 4.0] + [0.0] * (self.dims - 2)
        return SimpleNamespace(embeddings=[SimpleNamespace(values=vals) for _ in range(n)])


def _embedder(**kw):
    models = _FakeModels(**kw)
    return GeminiEmbedder(dimensions=4, client=SimpleNamespace(models=models)), models


def test_gemini_embedder_normalises_and_sets_config():
    emb, models = _embedder()

    vectors = emb.embed(["a", "b"])

    assert vectors == [pytest.approx([0.6, 0.8, 0.0, 0.0])] * 2
    call = models.calls[0]
    assert call["model"] == "gemini-embedding-001"
    assert call["config"].task_type == "SEMANTIC_SIMILARITY"
    assert call["config"].output_dimensionality == 4


def test_gemini_embedder_sends_batches_of_100():
    emb, models = _embedder()

    vectors = emb.embed([f"t{i}" for i in range(250)])

    assert len(vectors) == 250
    assert [len(c["contents"]) for c in models.calls] == [100, 100, 50]


@pytest.mark.parametrize(
    "kw",
    [
        dict(error=TimeoutError("timeout")),
        dict(count=1),  # fewer embeddings than texts
        dict(values=[1.0, 2.0]),  # wrong size
        dict(values=[float("nan"), 0.0, 0.0, 0.0]),  # invalid value
        dict(values=[0.0, 0.0, 0.0, 0.0]),  # zero vector
    ],
)
def test_gemini_embedder_bad_answers_make_it_unavailable(kw):
    emb, _ = _embedder(**kw)
    with pytest.raises(EmbeddingUnavailable):
        emb.embed(["a", "b"])


def test_gemini_embedder_logs_http_status_without_text(caplog):
    error = Exception("quota exceeded for 'secret text'")
    error.code = 429
    emb, _ = _embedder(error=error)

    with caplog.at_level(logging.WARNING), pytest.raises(EmbeddingUnavailable) as raised:
        emb.embed(["secret text"])

    assert "HTTP 429" in caplog.text and "secret text" not in caplog.text
    # The background job waits longer after a quota error (services/listing_embeddings.py).
    assert raised.value.status == 429


def test_gemini_embedder_error_without_http_status_has_no_status():
    emb, _ = _embedder(error=TimeoutError("timeout"))

    with pytest.raises(EmbeddingUnavailable) as raised:
        emb.embed(["a"])

    assert raised.value.status is None


def test_gemini_embedder_rejects_empty_text():
    emb, _ = _embedder()
    with pytest.raises(ValueError):
        emb.embed(["ok", "  "])


@pytest.mark.parametrize(
    "seconds,expected_ms", [(10, 10_000), (12.5, 12_500), (5, 10_000), (0.5, 10_000)]
)
def test_timeout_is_at_least_ten_seconds(seconds, expected_ms):
    emb = GeminiEmbedder(timeout_seconds=seconds, client=SimpleNamespace(models=None))
    assert emb.timeout_ms == expected_ms


EMBEDDING_ENV = ("GEMINI_EMBEDDING_MODEL", "EMBEDDING_DIMENSIONS", "EMBEDDING_TIMEOUT_SECONDS")


@pytest.mark.parametrize("api_key", [None, "", "   "], ids=["unset", "empty", "blank"])
def test_build_embedder_without_api_key_gives_none(monkeypatch, api_key):
    if api_key is None:
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    else:
        monkeypatch.setenv("GEMINI_API_KEY", api_key)
    assert build_embedder(settings=make_settings()) is None


@pytest.mark.parametrize("value", [None, "", "   "], ids=["unset", "empty", "blank"])
def test_build_embedder_uses_defaults_for_empty_settings(monkeypatch, value):
    monkeypatch.setenv("GEMINI_API_KEY", "key")
    for name in EMBEDDING_ENV:
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)

    emb = build_embedder(settings=make_settings())

    # The Settings defaults are the embedder's defaults.
    assert (emb.model, emb.dimensions, emb.timeout_ms) == (
        DEFAULT_MODEL,
        DEFAULT_DIMENSIONS,
        int(DEFAULT_TIMEOUT_SECONDS * 1000),
    )


@pytest.fixture
def fresh_settings():
    """get_settings() is cached: clear it so the test sees its own environment variables."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_build_embedder_reads_the_settings(monkeypatch, fresh_settings):
    # Surrounding spaces are dropped.
    monkeypatch.setenv("GEMINI_API_KEY", " key ")
    monkeypatch.setenv("GEMINI_EMBEDDING_MODEL", " other-model ")
    monkeypatch.setenv("EMBEDDING_DIMENSIONS", " 1536 ")
    monkeypatch.setenv("EMBEDDING_TIMEOUT_SECONDS", " 12.5 ")

    emb = build_embedder()  # no settings: get_settings() is used

    assert (emb.model, emb.dimensions, emb.timeout_ms) == ("other-model", 1536, 12_500)


# --- embedding at save time and fallbacks (R-06, NFR-11) -------------------------


def test_embed_listing_returns_none_when_unavailable():
    assert embed_listing(FakeEmbedder(), "Hiking", "Hike", "") == [1.0, 0.0, 0.0]
    assert embed_listing(FakeEmbedder(unavailable=True), "Hiking", "Hike", "") is None


def test_embed_categories():
    cats = [Category("hiking", "Hiking"), Category("board_games", "Board games")]
    assert embed_categories(FakeEmbedder(), cats) == {
        "hiking": [1.0, 0.0, 0.0],
        "board_games": [0.0, 1.0, 0.0],
    }
    assert embed_categories(FakeEmbedder(unavailable=True), cats) == {}


def test_listing_without_embedding_does_not_jump_to_the_top():
    """Found with the real service: category vectors are close to each other, so any
    category vector scored about 0.93 against a user vector while real listings scored
    about 0.85. A listing scored by its category vector was ranked first, even in a
    category the user is not interested in. The toy vectors reproduce this geometry."""
    cats = {
        "hiking": normalize([1.0, 0.3, 0.0, 0.0]),
        "board_games": normalize([1.0, 0.0, 0.3, 0.0]),
    }
    service = RecommendationService(cats)
    me = user(interest_category_ids=frozenset({"board_games"}))
    candidates = [
        listing("hike_no_vec", "hiking", days=1),  # not an interest, no embedding
        listing("board", "board_games", days=3, embedding=normalize([0.5, 0.0, 0.8, 0.33])),
        listing("board_no_vec", "board_games", days=2),  # interest, no embedding
    ]

    result = service.recommend(me, candidates, NOW)

    # The category vector of hiking would have outscored the real board games listing.
    assert cosine(service.user_vector(me), cats["hiking"]) > result.items[0].score
    # Scored listings first; a listing without an embedding follows only in an interest category.
    assert [(r.listing_id, r.score) for r in result.items] == [
        ("board", pytest.approx(0.709, abs=1e-3)),
        ("board_no_vec", None),
    ]


def test_without_any_vectors_interest_categories_are_shown_by_start_time():
    service = RecommendationService(category_vectors={})  # embedding service was down at start-up
    candidates = [
        listing("late", "hiking", days=5),
        listing("soon", "hiking", days=1),
        listing("other", "board_games", days=1),
    ]

    result = service.recommend(user(), candidates, NOW)

    assert [(r.listing_id, r.score) for r in result.items] == [("soon", None), ("late", None)]


def test_embedding_with_another_size_is_ignored_and_logged(service, caplog):
    # E.g. stored before EMBEDDING_DIMENSIONS was changed: treated as missing.
    me = user(history=(HistoryItem("laser_tag", embedding=[0.0, 0.0, 1.0, 0.0]),))
    candidates = [
        listing("old", "hiking", days=1, embedding=[1.0, 0.0, 0.0, 0.0]),
        listing("ok", "board_games", days=2, embedding=[0.0, 1.0, 0.0]),
    ]

    with caplog.at_level(logging.WARNING, logger="app.recommendations"):
        result = service.recommend(me, candidates, NOW)

    # "old" is shown like a listing without an embedding (interest category, after scored ones).
    assert [(r.listing_id, r.score) for r in result.items] == [("ok", 0.0), ("old", None)]
    assert [r.getMessage() for r in caplog.records] == [
        "ignoring history embedding laser_tag: 4 values, expected 3",
        "ignoring listing embedding old: 4 values, expected 3",
    ]
    assert "Listing old" not in caplog.text  # identifiers only, no text
    # The history item falls back to its category vector.
    assert service.user_vector(me) == pytest.approx(normalize([1.0, 0.0, 0.2]))


def test_category_vector_with_another_size_is_ignored(caplog):
    with caplog.at_level(logging.WARNING, logger="app.recommendations"):
        service = RecommendationService({"hiking": [1.0, 0.0, 0.0], "odd": [1.0, 0.0]})

    assert service.user_vector(user(interest_category_ids=frozenset({"odd"}))) is None
    assert [r.getMessage() for r in caplog.records] == [
        "ignoring category embedding odd: 2 values, expected 3"
    ]


def test_dimensions_can_be_given_explicitly():
    # Without category vectors (service down at start-up) the embedder's size is used.
    service = RecommendationService({}, dimensions=3)
    me = user(history=(HistoryItem("hiking", embedding=[1.0, 0.0, 0.0]),))

    result = service.recommend(me, [listing("a", embedding=[1.0, 0.0, 0.0])], NOW)

    assert [(r.listing_id, r.score) for r in result.items] == [("a", 1.0)]


def test_default_categories_are_unique_and_described():
    ids = [c.category_id for c in DEFAULT_CATEGORIES]
    assert 6 <= len(ids) == len(set(ids))
    assert all(c.name and c.description for c in DEFAULT_CATEGORIES)
    assert category_text(DEFAULT_CATEGORIES[0]) == (
        "Activity category: Hiking. walking on nature trails, in forests and mountains"
    )


def test_user_vector_is_normalised(service):
    me = user(
        interest_category_ids=frozenset({"hiking", "board_games"}),
        history=(HistoryItem("laser_tag", embedding=[0.0, 0.0, 1.0]),),
    )
    vec = service.user_vector(me)
    assert math.isclose(sum(x * x for x in vec), 1.0)
    assert vec[2] > 0  # history contributes


# --- time zones in is_recommendable ----------------------------------------------


@pytest.mark.parametrize("now_aware", [True, False], ids=["now-aware", "now-naive"])
@pytest.mark.parametrize("start_aware", [True, False], ids=["start-aware", "start-naive"])
@pytest.mark.parametrize(
    "offset,expected",
    [(timedelta(hours=1), True), (timedelta(0), False), (timedelta(hours=-1), False)],
    ids=["starts-later", "starts-now", "started"],
)
def test_naive_and_aware_times_are_compared_in_utc(start_aware, now_aware, offset, expected):
    # A naive value is taken to be in UTC, so all four combinations give the same answer.
    start = NOW + offset
    if not start_aware:
        start = start.replace(tzinfo=None)
    now = NOW if now_aware else NOW.replace(tzinfo=None)

    assert is_recommendable(listing("x", start_time=start), user(), now) is expected


@pytest.mark.parametrize("now", [NOW, NOW.replace(tzinfo=None)], ids=["now-aware", "now-naive"])
def test_istanbul_time_is_compared_in_utc(now):
    istanbul = timezone(timedelta(hours=3))
    # NOW is 12:00 UTC = 15:00 in Istanbul.
    started = listing("started", start_time=NOW.replace(hour=14, minute=30, tzinfo=istanbul))
    upcoming = listing("upcoming", start_time=NOW.replace(hour=15, minute=30, tzinfo=istanbul))

    assert not is_recommendable(started, user(), now)  # 11:30 UTC
    assert is_recommendable(upcoming, user(), now)  # 12:30 UTC


@pytest.mark.parametrize("vectors", [True, False], ids=["scored", "unscored"])
def test_recommend_sorts_mixed_naive_and_aware_times_in_utc(service, vectors):
    istanbul = timezone(timedelta(hours=3))
    hiking = [1.0, 0.0, 0.0] if vectors else None  # same score: only the start time decides
    candidates = [
        # 16:00 in Istanbul = 13:00 UTC
        listing("aware", embedding=hiking, start_time=NOW.replace(hour=16, tzinfo=istanbul)),
        # naive = UTC: 12:30 UTC, and 14:00 UTC
        listing("naive-soon", embedding=hiking, start_time=NOW.replace(minute=30, tzinfo=None)),
        listing("naive-late", embedding=hiking, start_time=NOW.replace(hour=14, tzinfo=None)),
    ]

    result = service.recommend(user(), candidates, NOW)

    assert [r.listing_id for r in result.items] == ["naive-soon", "aware", "naive-late"]
    assert all((r.score is not None) is vectors for r in result.items)
