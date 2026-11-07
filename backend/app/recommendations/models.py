"""Data types of the recommendation engine (WBS-12.1; FR-39, FR-40; UC-16).

The engine does not read the database itself: the caller (the listing and profile
modules, later a pgvector repository) passes the candidate listings and the
user's context. Field names follow the domain model of the Requirements Analysis.
"""
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

Vector = list[float]


class ListingStatus(str, Enum):
    """Listing states of the Requirements Specification (Section 2, "Listing states")."""

    DRAFT = "draft"
    UNDER_REVIEW = "under_review"   # flagged by the content moderation (FR-45)
    OPEN = "open"                   # accepting requests
    FULL = "full"                   # only waitlist requests (FR-24)
    STARTED = "started"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class Audience(str, Enum):
    EVERYONE = "everyone"
    VERIFIED_STUDENTS = "verified_students"
    ONE_UNIVERSITY = "one_university"
    CLUB_MEMBERS = "club_members"


@dataclass(frozen=True)
class Category:
    category_id: str
    name: str
    description: str = ""


@dataclass(frozen=True)
class ListingCandidate:
    listing_id: str
    organizer_id: str
    category_id: str
    title: str
    description: str
    start_time: datetime
    capacity: int
    status: ListingStatus = ListingStatus.OPEN
    approved_count: int = 0          # approved participations
    offered_count: int = 0           # places reserved by active waitlist offers (FR-25)
    audience: Audience = Audience.EVERYONE
    restricted_university_id: str | None = None
    club_id: str | None = None
    embedding: Vector | None = None  # stored when the listing was saved; None if not computed yet

    @property
    def is_full(self) -> bool:
        # The organizer counts towards the capacity (FR-24).
        return 1 + self.approved_count + self.offered_count >= self.capacity


@dataclass(frozen=True)
class HistoryItem:
    """An activity the user took part in before (approved or attended)."""

    category_id: str
    embedding: Vector | None = None


@dataclass(frozen=True)
class UserContext:
    user_id: str
    interest_category_ids: frozenset[str] = frozenset()
    history: tuple[HistoryItem, ...] = ()
    # Listings the user has any participation in (request, waitlist, approval,
    # rejection …): the user cannot send another request to them (FR-22).
    participated_listing_ids: frozenset[str] = frozenset()
    blocked_user_ids: frozenset[str] = frozenset()      # users this user blocked
    blocked_by_user_ids: frozenset[str] = frozenset()   # users who blocked this user (FR-38)
    verified_university_id: str | None = None
    club_ids: frozenset[str] = frozenset()               # accepted club memberships


class ResultStatus(str, Enum):
    OK = "ok"
    NO_INTERESTS = "no_interests"   # UC-16 E2: ask the user to select interests
    NO_LISTINGS = "no_listings"     # UC-16 E1: show "No recommendations yet"


@dataclass(frozen=True)
class Recommendation:
    listing_id: str
    score: float | None   # cosine similarity; None when ranked by the category fallback


@dataclass(frozen=True)
class RecommendationResult:
    status: ResultStatus
    items: list[Recommendation] = field(default_factory=list)
