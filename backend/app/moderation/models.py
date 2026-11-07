"""Data types of the content moderation service (WBS-14.1, FR-44 – FR-46)."""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


class ModerationCategory(str, Enum):
    """Classes of FR-44. Everything except SAFE is flagged for review."""

    SAFE = "safe"
    SPAM = "spam"
    HARASSMENT_OR_HATE = "harassment_or_hate"
    SEXUAL = "sexual"
    DANGEROUS = "dangerous"


class ContentType(str, Enum):
    LISTING = "listing"
    MESSAGE = "message"
    BIO = "bio"


class CheckSource(str, Enum):
    """Which check produced the result (stored on the moderation case)."""

    AI_CLASSIFICATION = "ai_classification"
    KEYWORD_LIST = "keyword_list"
    MANIPULATION_GUARD = "manipulation_guard"
    EMPTY_TEXT = "empty_text"


class Visibility(str, Enum):
    """Who may see a piece of content after the check (FR-45)."""

    PUBLIC = "public"
    # Hidden from everyone except its author / organizer.
    AUTHOR_ONLY = "author_only"
    # Removed from discovery; the organizer and approved participants can still open it.
    PARTICIPANTS_ONLY = "participants_only"


class CaseStatus(str, Enum):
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
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass(frozen=True)
class ModerationResult:
    category: ModerationCategory
    source: CheckSource
    visibility: Visibility
    case_id: str | None = None

    @property
    def flagged(self) -> bool:
        return self.category is not ModerationCategory.SAFE

    @property
    def under_review(self) -> bool:
        """True when the author must be told that the content is under review (FR-45)."""
        return self.flagged
