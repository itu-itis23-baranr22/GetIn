"""Content moderation (WBS-14.1). See service.py for how other modules use it."""
import os

from .classifier import DEFAULT_MODEL, ClassifierUnavailable, GeminiClassifier, TextClassifier
from .keywords import InMemoryKeywordStore, Keyword, KeywordStore
from .models import (CaseStatus, CheckSource, ContentRef, ContentType, ModerationCase,
                     ModerationCategory, ModerationResult, Visibility)
from .queue import InMemoryModerationQueue, ModerationQueue
from .service import ModerationService, visibility_for


def build_moderation_service(keywords: KeywordStore | None = None,
                             queue: ModerationQueue | None = None) -> ModerationService:
    """Create the service from environment variables.

    GEMINI_API_KEY               without it, only the keyword list is used
    GEMINI_MODERATION_MODEL      default: DEFAULT_MODEL
    MODERATION_TIMEOUT_SECONDS   default: 5
    """
    api_key = os.getenv("GEMINI_API_KEY")
    classifier = None
    if api_key:
        classifier = GeminiClassifier(
            api_key=api_key,
            model=os.getenv("GEMINI_MODERATION_MODEL", DEFAULT_MODEL),
            timeout_seconds=float(os.getenv("MODERATION_TIMEOUT_SECONDS", "5")),
        )
    return ModerationService(classifier, keywords or InMemoryKeywordStore(),
                             queue or InMemoryModerationQueue())


__all__ = [
    "CaseStatus", "CheckSource", "ClassifierUnavailable", "ContentRef", "ContentType",
    "GeminiClassifier", "InMemoryKeywordStore", "InMemoryModerationQueue", "Keyword",
    "KeywordStore", "ModerationCase", "ModerationCategory", "ModerationQueue",
    "ModerationResult", "ModerationService", "TextClassifier", "Visibility",
    "build_moderation_service", "visibility_for",
]
