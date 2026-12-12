"""Which listings may be recommended to a user (FR-39, US-26-S3)."""

from datetime import UTC, datetime

from .models import Audience, ListingCandidate, ListingStatus, UserContext


def is_recommendable(listing: ListingCandidate, user: UserContext, now: datetime) -> bool:
    """Whether `listing` may be recommended to `user` at the time `now`.

    listing.start_time and `now` are converted to UTC before they are compared; a value
    without time zone information (naive datetime) is taken to be in UTC.
    """
    # Only open listings accept new requests; draft, under review, full, started,
    # completed and cancelled ones are never recommended.
    if listing.status != ListingStatus.OPEN:
        return False
    if _as_utc(listing.start_time) <= _as_utc(now):  # started
        return False
    if listing.is_full:  # full listings only accept waitlist requests
        return False
    if listing.organizer_id == user.user_id:  # own listing
        return False
    if listing.listing_id in user.participated_listing_ids:  # already joined or requested
        return False
    if (
        listing.organizer_id in user.blocked_user_ids
        or listing.organizer_id in user.blocked_by_user_ids
    ):
        return False
    return _may_join(listing, user)


def _as_utc(value: datetime) -> datetime:
    """`value` in UTC; a naive datetime (no UTC offset) is taken to be in UTC already."""
    if value.utcoffset() is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _may_join(listing: ListingCandidate, user: UserContext) -> bool:
    """Audience restrictions (FR-09, FR-16): do not recommend what the user cannot join."""
    if listing.audience is Audience.VERIFIED_STUDENTS:
        return user.verified_university_id is not None
    if listing.audience is Audience.ONE_UNIVERSITY:
        return (
            user.verified_university_id is not None
            and user.verified_university_id == listing.restricted_university_id
        )
    if listing.audience is Audience.CLUB_MEMBERS:
        return listing.club_id is not None and listing.club_id in user.club_ids
    return True
