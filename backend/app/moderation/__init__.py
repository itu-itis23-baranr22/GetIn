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
from .queue import (
    InMemoryModerationQueue,
    InMemoryPendingRecheckStore,
    ModerationQueue,
    PendingRecheckStore,
)
from .service import (
    ModerationService,
    fallback_check_count,
    reset_fallback_check_count,
    visibility_for,
)


def build_classifier(*, settings: Settings | None = None) -> TextClassifier | None:
    """Create the Gemini classifier from settings, or None when GEMINI_API_KEY is unset."""
    if settings is None:
        settings = get_settings()
    if not settings.gemini_api_key:
        return None
    return GeminiClassifier(
        api_key=settings.gemini_api_key,
        model=settings.gemini_moderation_model,
        timeout_seconds=settings.moderation_timeout_seconds,
    )


def build_moderation_service(
    keywords: KeywordStore | None = None,
    queue: ModerationQueue | None = None,
    pending: PendingRecheckStore | None = None,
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
    return ModerationService(
        build_classifier(settings=settings),
        keywords or InMemoryKeywordStore(DEFAULT_KEYWORDS),
        queue or InMemoryModerationQueue(),
        pending,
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
    "InMemoryPendingRecheckStore",
    "Keyword",
    "KeywordStore",
    "ModerationCase",
    "ModerationCategory",
    "ModerationQueue",
    "ModerationResult",
    "ModerationService",
    "PendingRecheckStore",
    "TextClassifier",
    "Visibility",
    "build_classifier",
    "build_moderation_service",
    "fallback_check_count",
    "reset_fallback_check_count",
    "visibility_for",
]
