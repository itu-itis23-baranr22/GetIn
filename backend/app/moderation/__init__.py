"""Content moderation (WBS-14.1). See service.py for how other modules use it."""

from app.core.config import Settings, get_settings

from .classifier import (
    ClassifierUnavailable,
    GeminiClassifier,
    TextClassifier,
)
from .default_keywords import DEFAULT_KEYWORDS
from .keywords import InMemoryKeywordStore, Keyword, KeywordStore
from .models import (
    CaseStatus,
    CheckSource,
    ContentRef,
    ContentType,
    ModerationCase,
    ModerationCategory,
    ModerationResult,
    Visibility,
)
from .queue import InMemoryModerationQueue, ModerationQueue
from .service import ModerationService, visibility_for


def build_moderation_service(
    keywords: KeywordStore | None = None,
    queue: ModerationQueue | None = None,
    *,
    settings: Settings | None = None,
) -> ModerationService:
    """Create the service from the application settings (app.core.config.Settings).

    gemini_api_key               GEMINI_API_KEY; without it, only the keyword list is used
    gemini_moderation_model      GEMINI_MODERATION_MODEL
    moderation_timeout_seconds   MODERATION_TIMEOUT_SECONDS, at least MIN_TIMEOUT_SECONDS

    An empty value counts as unset and gives the default. Without `settings`, get_settings()
    is used. Without `keywords`, the keyword list starts with DEFAULT_KEYWORDS.
    """
    if settings is None:
        settings = get_settings()
    classifier = None
    if settings.gemini_api_key:
        classifier = GeminiClassifier(
            api_key=settings.gemini_api_key,
            model=settings.gemini_moderation_model,
            timeout_seconds=settings.moderation_timeout_seconds,
        )
    return ModerationService(
        classifier,
        keywords or InMemoryKeywordStore(DEFAULT_KEYWORDS),
        queue or InMemoryModerationQueue(),
    )


__all__ = [
    "CaseStatus",
    "CheckSource",
    "ClassifierUnavailable",
    "ContentRef",
    "ContentType",
    "DEFAULT_KEYWORDS",
    "GeminiClassifier",
    "InMemoryKeywordStore",
    "InMemoryModerationQueue",
    "Keyword",
    "KeywordStore",
    "ModerationCase",
    "ModerationCategory",
    "ModerationQueue",
    "ModerationResult",
    "ModerationService",
    "TextClassifier",
    "Visibility",
    "build_moderation_service",
    "visibility_for",
]
