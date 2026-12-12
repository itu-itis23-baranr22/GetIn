"""Data types of the content moderation service (WBS-14.1, FR-44 – FR-46)."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum


class ModerationCategory(StrEnum):
    """Classes of FR-44. Everything except SAFE is flagged for review."""

    SAFE = "safe"
    SPAM = "spam"
    HARASSMENT_OR_HATE = "harassment_or_hate"
    SEXUAL = "sexual"
    DANGEROUS = "dangerous"


class ContentType(StrEnum):
    LISTING = "listing"
    MESSAGE = "message"
    BIO = "bio"


class CheckSource(StrEnum):
    """Which check produced the result (stored on the moderation case)."""

    GEMINI = "gemini"
    KEYWORD_FALLBACK = "keyword_fallback"
    GEMINI_RECHECK = "gemini_recheck"
    EMPTY_TEXT = "empty_text"


class Visibility(StrEnum):
    """Who may see a piece of content after the check (FR-45)."""

    PUBLIC = "public"
    # Hidden from everyone except its author / organizer.
    AUTHOR_ONLY = "author_only"
    # Removed from discovery; the organizer and approved participants can still open it.
    PARTICIPANTS_ONLY = "participants_only"


class CaseStatus(StrEnum):
    OPEN = "open"
    RESOLVED = "resolved"


@dataclass(frozen=True)
class ContentRef:
    """The content to check. Only `text` is ever sent to the AI service (NFR-05)."""

    content_type: ContentType
    content_id: str
    text: str
    is_edit: bool = False
    # Only relevant for listings: an edited listing that already has approved
    # participants stays visible to them (FR-45, US-28-S7).
    has_approved_participants: bool = False


@dataclass
class ModerationCase:
    """One item of the moderation queue (ModerationCase in the domain model)."""

    case_id: str
    content_type: ContentType
    content_id: str
    category: ModerationCategory
    source: CheckSource
    status: CaseStatus = CaseStatus.OPEN
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True)
class ModerationResult:
    category: ModerationCategory
    source: CheckSource
    visibility: Visibility
    case_id: str | None = None
    pending_recheck: bool = False

    @property
    def flagged(self) -> bool:
        return self.category is not ModerationCategory.SAFE

    @property
    def under_review(self) -> bool:
        """True when the author must be told that the content is under review (FR-45)."""
        return self.flagged
