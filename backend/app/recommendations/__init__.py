"""Personalised recommendations (WBS-12.1). See service.py for the ranking."""

import os

from .default_categories import DEFAULT_CATEGORIES
from .eligibility import is_recommendable
from .embeddings import (
    DEFAULT_DIMENSIONS,
    DEFAULT_MODEL,
    DEFAULT_TIMEOUT_SECONDS,
    Embedder,
    EmbeddingUnavailable,
    GeminiEmbedder,
    category_text,
    embed_categories,
    embed_listing,
    listing_text,
)
from .models import (
    Audience,
    Category,
    HistoryItem,
    ListingCandidate,
    ListingStatus,
    Recommendation,
    RecommendationResult,
    ResultStatus,
    UserContext,
    Vector,
)
from .service import HISTORY_WEIGHT, MAX_RECOMMENDATIONS, RecommendationService


def _env(name: str) -> str | None:
    value = os.getenv(name)
    return value.strip() if value and value.strip() else None


def build_embedder() -> GeminiEmbedder | None:
    """Create the embedder from environment variables; None without an API key.

    GEMINI_API_KEY               without it, recommendations use the category fallback
    GEMINI_EMBEDDING_MODEL       default: DEFAULT_MODEL
    EMBEDDING_DIMENSIONS         default: DEFAULT_DIMENSIONS
    EMBEDDING_TIMEOUT_SECONDS    default: DEFAULT_TIMEOUT_SECONDS (minimum 10)
    """
    api_key = _env("GEMINI_API_KEY")
    if not api_key:
        return None
    return GeminiEmbedder(
        api_key=api_key,
        model=_env("GEMINI_EMBEDDING_MODEL") or DEFAULT_MODEL,
        dimensions=int(_env("EMBEDDING_DIMENSIONS") or DEFAULT_DIMENSIONS),
        timeout_seconds=float(_env("EMBEDDING_TIMEOUT_SECONDS") or DEFAULT_TIMEOUT_SECONDS),
    )


__all__ = [
    "Audience",
    "Category",
    "DEFAULT_CATEGORIES",
    "Embedder",
    "EmbeddingUnavailable",
    "GeminiEmbedder",
    "HISTORY_WEIGHT",
    "HistoryItem",
    "ListingCandidate",
    "ListingStatus",
    "MAX_RECOMMENDATIONS",
    "Recommendation",
    "RecommendationResult",
    "RecommendationService",
    "ResultStatus",
    "UserContext",
    "Vector",
    "build_embedder",
    "category_text",
    "embed_categories",
    "embed_listing",
    "is_recommendable",
    "listing_text",
]
