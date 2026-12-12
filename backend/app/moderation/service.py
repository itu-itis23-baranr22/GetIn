"""Content moderation service (WBS-14.1; FR-44 – FR-46; UC-17).

The listing, message and profile modules call `ModerationService.check()` every
time a text is created or edited, and use the returned `visibility`:

    result = moderation.check(ContentRef(ContentType.MESSAGE, message_id, text))
    if result.under_review:
        ...  # hide the content as result.visibility says, notify the author (FR-27)
"""

import logging

from .classifier import ClassifierUnavailable, TextClassifier
from .guard import looks_like_manipulation
from .keywords import KeywordStore, match_keyword
from .models import (
    CheckSource,
    ContentRef,
    ContentType,
    ModerationCategory,
    ModerationResult,
    Visibility,
)
from .queue import ModerationQueue

log = logging.getLogger(__name__)


def visibility_for(ref: ContentRef, flagged: bool) -> Visibility:
    """FR-45: flagged content is hidden from other users; an edited listing that
    already has approved participants is only removed from discovery."""
    if not flagged:
        return Visibility.PUBLIC
    if ref.content_type is ContentType.LISTING and ref.is_edit and ref.has_approved_participants:
        return Visibility.PARTICIPANTS_ONLY
    return Visibility.AUTHOR_ONLY


class ModerationService:
    def __init__(
        self, classifier: TextClassifier | None, keywords: KeywordStore, queue: ModerationQueue
    ) -> None:
        # classifier is None when no API key is configured: the keyword list is used.
        self._classifier = classifier
        self._keywords = keywords
        self._queue = queue

    def check(self, ref: ContentRef) -> ModerationResult:
        category, source = self._classify(ref.text)

        # UC-17 E2, NFR-17: an embedded instruction never changes the result; it is
        # only logged, with identifiers and never the text (NFR-05).
        if source is not CheckSource.EMPTY_TEXT and looks_like_manipulation(ref.text):
            log.warning(
                "possible manipulation attempt: %s %s", ref.content_type.value, ref.content_id
            )

        flagged = category is not ModerationCategory.SAFE
        case_id = None
        if flagged:
            case_id = self._queue.flag(ref.content_type, ref.content_id, category, source).case_id
            # Log identifiers only, never the text (personal data, NFR-05).
            log.info(
                "content flagged: %s %s as %s by %s (case %s)",
                ref.content_type.value,
                ref.content_id,
                category.value,
                source.value,
                case_id,
            )
        return ModerationResult(
            category=category,
            source=source,
            visibility=visibility_for(ref, flagged),
            case_id=case_id,
        )

    def _classify(self, text: str) -> tuple[ModerationCategory, CheckSource]:
        if not text or not text.strip():
            return ModerationCategory.SAFE, CheckSource.EMPTY_TEXT
        if self._classifier is not None:
            try:
                return self._classifier.classify(text), CheckSource.AI_CLASSIFICATION
            except ClassifierUnavailable:
                pass  # FR-46: fall back to the keyword list
        keyword = match_keyword(text, self._keywords.all())
        if keyword is not None:
            return keyword.category, CheckSource.KEYWORD_LIST
        return ModerationCategory.SAFE, CheckSource.KEYWORD_LIST
