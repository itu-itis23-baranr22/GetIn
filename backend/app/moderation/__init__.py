"""Content moderation (WBS-14.1). See service.py for how other modules use it."""

import os

from .classifier import (
    DEFAULT_MODEL,
    DEFAULT_TIMEOUT_SECONDS,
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


def _env(name: str) -> str | None:
    """The value of an environment variable; unset, empty or blank give None."""
    value = os.getenv(name, "").strip()
    return value or None


def build_moderation_service(
    keywords: KeywordStore | None = None, queue: ModerationQueue | None = None
) -> ModerationService:
    """Create the service from environment variables (an empty value counts as unset).

    GEMINI_API_KEY               without it, only the keyword list is used
    GEMINI_MODERATION_MODEL      default: DEFAULT_MODEL
    MODERATION_TIMEOUT_SECONDS   default: DEFAULT_TIMEOUT_SECONDS, at least MIN_TIMEOUT_SECONDS

    Without `keywords`, the keyword list starts with DEFAULT_KEYWORDS.
    """
    api_key = _env("GEMINI_API_KEY")
    classifier = None
    if api_key:
        timeout = _env("MODERATION_TIMEOUT_SECONDS")
        classifier = GeminiClassifier(
            api_key=api_key,
            model=_env("GEMINI_MODERATION_MODEL") or DEFAULT_MODEL,
            timeout_seconds=float(timeout) if timeout else DEFAULT_TIMEOUT_SECONDS,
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
