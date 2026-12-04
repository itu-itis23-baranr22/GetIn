"""Listing form from a description (WBS-13.1, #48; FR-41 – FR-43). See service.py."""

from app.core.config import Settings, get_settings

from .extractor import GeminiListingExtractor, ListingExtractor
from .models import Answer, CategoryOption, ExtractionUnavailable


def build_extractor(*, settings: Settings | None = None) -> ListingExtractor | None:
    """Create the extractor from the application settings (app.core.config.Settings).

    gemini_api_key               GEMINI_API_KEY; without it there is no extractor and
                                 POST /listings/parse-description answers 503
    gemini_extraction_model      GEMINI_EXTRACTION_MODEL
    extraction_timeout_seconds   EXTRACTION_TIMEOUT_SECONDS, at least MIN_TIMEOUT_SECONDS

    An empty value counts as unset and gives the default. Without `settings`, get_settings()
    is used.
    """
    if settings is None:
        settings = get_settings()
    if not settings.gemini_api_key:
        return None
    return GeminiListingExtractor(
        api_key=settings.gemini_api_key,
        model=settings.gemini_extraction_model,
        timeout_seconds=settings.extraction_timeout_seconds,
    )


__all__ = [
    "Answer",
    "CategoryOption",
    "ExtractionUnavailable",
    "GeminiListingExtractor",
    "ListingExtractor",
    "build_extractor",
]
