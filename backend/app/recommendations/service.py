"""Recommendation engine (WBS-12.1; FR-39, FR-40; UC-16).

User vector = normalise(interest vector + HISTORY_WEIGHT × history vector), where
  - the interest vector is the mean of the vectors of the user's interest categories,
  - the history vector is the mean of the embeddings of activities the user took part in
    (an activity without an embedding is represented by its category vector).
A user without history gets the interest vector only (FR-40, US-26-S2). A user
without interests is asked to select them (UC-16 E1), also when they have history.

Listings with an embedding are ranked by cosine similarity to the user vector.
Listings without an embedding are not scored: category vectors are all close to
any user vector (about 0.93 with Gemini, against about 0.85 for real listings), so
a category vector would put such a listing first even outside the user's
interests. They are shown after the scored listings, by start time, and only when
they belong to one of the user's interest categories. The same applies when no
vectors are available at all (embedding service down at start-up). An embedding
whose size differs from the expected dimensions is treated as missing.

With pgvector the same ranking is one query (services/recommendations.py):

    SELECT l.id FROM listings l JOIN listing_embeddings e ON e.listing_id = l.id
    WHERE <participation_service.joinable_conditions> AND l.status = 'open'
    ORDER BY e.embedding <=> :user_vector, l.start_time, l.id
    LIMIT 10;

On other databases (SQLite in the tests) services/recommendations.py loads the same
candidates and calls rank().
"""

import logging
from collections.abc import Iterable
from datetime import datetime

from .eligibility import _as_utc, is_recommendable
from .embeddings import DEFAULT_DIMENSIONS
from .models import (
    ListingCandidate,
    Recommendation,
    RecommendationResult,
    ResultStatus,
    UserContext,
    Vector,
)
from .vectors import cosine, mean, normalize

log = logging.getLogger(__name__)

MAX_RECOMMENDATIONS = 10  # FR-39
# Interests count five times as much as history: with 1.0, users with history got
# only 40% interest matches in their first 5 recommendations (FR-39 asks for at
# least 70%). Measured on a small sample; the final value is set in the AI evaluation (#53).
HISTORY_WEIGHT = 0.2


class RecommendationService:
    def __init__(
        self,
        category_vectors: dict[str, Vector],
        history_weight: float = HISTORY_WEIGHT,
        limit: int = MAX_RECOMMENDATIONS,
        dimensions: int | None = None,
    ) -> None:
        """`dimensions` is the size of the stored embeddings (the embedder's dimensions);
        by default the size of the category vectors, or DEFAULT_DIMENSIONS without them."""
        if dimensions is None:
            dimensions = (
                len(next(iter(category_vectors.values())))
                if category_vectors
                else DEFAULT_DIMENSIONS
            )
        self._dimensions = dimensions
        self._categories = {
            c: v for c, v in category_vectors.items() if self._checked(v, "category", c) is not None
        }
        self._history_weight = history_weight
        self._limit = limit

    def user_vector(self, user: UserContext) -> Vector | None:
        interest = mean(
            self._categories[c] for c in sorted(user.interest_category_ids) if c in self._categories
        )
        history = mean(
            v
            for v in (self._history_vector(h.embedding, h.category_id) for h in user.history)
            if v is not None
        )
        if interest is None and history is None:
            return None
        if history is None:
            return normalize(interest)
        if interest is None:
            return normalize(history)
        return normalize(
            [i + self._history_weight * h for i, h in zip(interest, history, strict=True)]
        )

    def recommend(
        self, user: UserContext, candidates: Iterable[ListingCandidate], now: datetime
    ) -> RecommendationResult:
        if not user.interest_category_ids:  # UC-16 E1, also for users with history
            return RecommendationResult(ResultStatus.NO_INTERESTS)

        items = self.rank(user, [c for c in candidates if is_recommendable(c, user, now)])
        if not items:
            return RecommendationResult(ResultStatus.NO_LISTINGS)
        return RecommendationResult(ResultStatus.OK, items)

    def rank(self, user: UserContext, eligible: Iterable[ListingCandidate]) -> list[Recommendation]:
        """Ranks listings that are already known to be eligible (e.g. filtered in SQL by
        services/recommendations.py); at most `limit` items."""
        user_vec = self.user_vector(user)

        scored: list[tuple[float, ListingCandidate]] = []
        unscored: list[ListingCandidate] = []
        for listing in eligible:
            vec = self._checked(listing.embedding, "listing", listing.listing_id)
            if user_vec is not None and vec is not None:
                scored.append((cosine(user_vec, vec), listing))
            elif listing.category_id in user.interest_category_ids:
                unscored.append(listing)  # no embedding: interest category, by start time

        # Start times are compared in UTC, as in is_recommendable: candidates may mix naive
        # and aware datetimes, which cannot be compared directly.
        scored.sort(key=lambda s: (-s[0], _as_utc(s[1].start_time), s[1].listing_id))
        unscored.sort(key=lambda c: (_as_utc(c.start_time), c.listing_id))
        items = [Recommendation(c.listing_id, round(score, 4)) for score, c in scored]
        items += [Recommendation(c.listing_id, None) for c in unscored]
        return items[: self._limit]

    def _history_vector(self, embedding: Vector | None, category_id: str) -> Vector | None:
        vec = self._checked(embedding, "history", category_id)
        return vec if vec is not None else self._categories.get(category_id)

    def _checked(self, embedding: Vector | None, kind: str, ref: str) -> Vector | None:
        """The embedding, or None when it is missing or has another size (e.g. after a
        change of EMBEDDING_DIMENSIONS). Only identifiers are logged, never text."""
        if embedding is None:
            return None
        if len(embedding) != self._dimensions:
            log.warning(
                "ignoring %s embedding %s: %d values, expected %d",
                kind,
                ref,
                len(embedding),
                self._dimensions,
            )
            return None
        return embedding
