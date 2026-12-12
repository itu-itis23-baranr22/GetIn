"""Text embeddings with the Gemini embedding API (WBS-12.1, risk R-06).

Embeddings are computed once when a listing is saved and once for each category,
never when recommendations are requested, so the free quota is enough and no
model has to run on the 512 MB hosting tier. Only the listing's category, title
and description are sent (NFR-05); the location is never part of the text.
"""

import logging
import math
from collections.abc import Sequence
from typing import Any, Protocol

from .models import Category, Vector
from .vectors import normalize

log = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-embedding-001"
DEFAULT_DIMENSIONS = 768
DEFAULT_TIMEOUT_SECONDS = 10.0
MIN_TIMEOUT_SECONDS = 10.0  # the Gemini API rejects shorter deadlines with HTTP 400
BATCH_SIZE = 100
MAX_TEXT_CHARS = 2000
# The same task type for listings, categories and history keeps all vectors comparable.
TASK_TYPE = "SEMANTIC_SIMILARITY"


class EmbeddingUnavailable(Exception):
    """The embedding service could not return valid vectors (error, timeout, quota, bad output).

    `status` is the HTTP status of an API error, e.g. 429 when the quota is used up; None for
    other failures. The background job waits longer after a 429 (services/listing_embeddings.py).
    """

    def __init__(self, message: str, *, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class Embedder(Protocol):
    dimensions: int

    def embed(self, texts: Sequence[str]) -> list[Vector]: ...


def listing_text(category_name: str, title: str, description: str) -> str:
    """The text that represents a listing. No location, no organizer (NFR-05)."""
    text = f"Category: {category_name}\nTitle: {title.strip()}\n{description.strip()}"
    return text[:MAX_TEXT_CHARS]


def category_text(category: Category) -> str:
    text = f"Activity category: {category.name}"
    if category.description:
        text += f". {category.description}"
    return text


class GeminiEmbedder:
    def __init__(
        self,
        api_key: str | None = None,
        model: str = DEFAULT_MODEL,
        dimensions: int = DEFAULT_DIMENSIONS,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        client: Any = None,
    ) -> None:
        self.model = model
        self.dimensions = dimensions
        if timeout_seconds < MIN_TIMEOUT_SECONDS:
            log.warning(
                "embedding timeout %.1f s raised to the API minimum of %.0f s",
                timeout_seconds,
                MIN_TIMEOUT_SECONDS,
            )
            timeout_seconds = MIN_TIMEOUT_SECONDS
        self.timeout_ms = int(timeout_seconds * 1000)
        if client is None:
            from google import genai
            from google.genai import types

            client = genai.Client(
                api_key=api_key, http_options=types.HttpOptions(timeout=self.timeout_ms)
            )
        self._client = client

    def embed(self, texts: Sequence[str]) -> list[Vector]:
        if any(not t or not t.strip() for t in texts):
            raise ValueError("cannot embed an empty text")
        vectors: list[Vector] = []
        for start in range(0, len(texts), BATCH_SIZE):
            vectors += self._embed_batch(list(texts[start : start + BATCH_SIZE]))
        return vectors

    def _embed_batch(self, batch: list[str]) -> list[Vector]:
        from google.genai import types

        config = types.EmbedContentConfig(
            task_type=TASK_TYPE, output_dimensionality=self.dimensions
        )
        try:
            response = self._client.models.embed_content(
                model=self.model, contents=batch, config=config
            )
        except Exception as exc:  # network error, timeout, quota (429), server error
            status = getattr(exc, "code", None) or getattr(exc, "status_code", None)
            log.warning(
                "embedding unavailable: %s%s",
                type(exc).__name__,
                f" (HTTP {status})" if status else "",
            )
            raise EmbeddingUnavailable(
                type(exc).__name__, status=status if isinstance(status, int) else None
            ) from exc
        return self._parse(response, len(batch))

    def _parse(self, response: Any, expected: int) -> list[Vector]:
        embeddings = getattr(response, "embeddings", None) or []
        if len(embeddings) != expected:
            raise EmbeddingUnavailable(f"expected {expected} embeddings, got {len(embeddings)}")
        vectors = []
        for e in embeddings:
            values = list(getattr(e, "values", None) or [])
            if len(values) != self.dimensions or not all(math.isfinite(x) for x in values):
                raise EmbeddingUnavailable("embedding has the wrong size or invalid values")
            try:
                vectors.append(normalize(values))
            except ValueError as exc:
                raise EmbeddingUnavailable("zero embedding") from exc
        return vectors


def embed_listing(
    embedder: Embedder, category_name: str, title: str, description: str
) -> Vector | None:
    """Embedding to store with a saved listing, or None if the service is unavailable.

    A listing without an embedding is still recommended through its category
    vector; a scheduler job can fill the missing embeddings later.
    """
    try:
        return embedder.embed([listing_text(category_name, title, description)])[0]
    except EmbeddingUnavailable:
        return None


def embed_categories(embedder: Embedder, categories: Sequence[Category]) -> dict[str, Vector]:
    """Category vectors, computed once at start-up (or when the category list changes)."""
    if not categories:
        return {}
    try:
        vectors = embedder.embed([category_text(c) for c in categories])
    except EmbeddingUnavailable:
        return {}
    return {c.category_id: v for c, v in zip(categories, vectors, strict=True)}
