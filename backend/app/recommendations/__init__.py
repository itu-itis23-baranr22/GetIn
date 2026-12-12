"""Personalised recommendations (WBS-12.1). See service.py for the ranking."""

from app.core.config import Settings, get_settings

from .default_categories import DEFAULT_CATEGORIES
from .eligibility import is_recommendable
from .embeddings import (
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


def build_embedder(*, settings: Settings | None = None) -> GeminiEmbedder | None:
    """Create the embedder from the application settings; None without an API key.

    gemini_api_key               GEMINI_API_KEY; without it, the category fallback is used
    gemini_embedding_model       GEMINI_EMBEDDING_MODEL
    embedding_dimensions         EMBEDDING_DIMENSIONS
    embedding_timeout_seconds    EMBEDDING_TIMEOUT_SECONDS, at least MIN_TIMEOUT_SECONDS

    An empty value counts as unset and gives the default. Without `settings`, get_settings()
    is used.
    """
    if settings is None:
        settings = get_settings()
    if not settings.gemini_api_key:
        return None
    return GeminiEmbedder(
        api_key=settings.gemini_api_key,
        model=settings.gemini_embedding_model,
        dimensions=settings.embedding_dimensions,
        timeout_seconds=settings.embedding_timeout_seconds,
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
