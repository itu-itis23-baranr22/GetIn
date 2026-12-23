"""US-26 — Get personalized recommendations (FR-39, FR-40; UC-16).

Toy vectors: one axis per category. FakeClock: 2026-11-20 09:00 UTC.
"""

import uuid
from datetime import UTC, datetime

import pytest

from app.models.category import category_id_for
from app.models.club import Club, ClubMember
from app.models.embedding import CategoryEmbedding, ListingEmbedding
from app.models.listing import Audience, ListingStatus, ModerationStatus
from app.models.participation import JoinRequestStatus
from app.models.university import University
from app.models.user import User
from app.services import listing_embeddings

from .conftest import (
    API,
    CATEGORY_KEYS,
    RECOMMENDATIONS,
    FakeEmbedder,
    add_listing,
    add_request,
    assert_problem,
    axis,
    ids,
    recommend,
    user,
)

S = JoinRequestStatus


@pytest.fixture
def ranked(session_factory, organizer_id, category_vectors):
    """Hiking and board games listings (the interests), laser tag and a concert (outside)."""
    return {
        "hiking": add_listing(
            session_factory, organizer_id, "hiking", days=1, embedding=axis("hiking")
        ),
        "board_games": add_listing(
            session_factory, organizer_id, "board_games", days=2, embedding=axis("board_games")
        ),
        "concert": add_listing(
            session_factory, organizer_id, "concert", days=4, embedding=axis("concert")
        ),
        "laser_tag": add_listing(
            session_factory, organizer_id, "laser_tag", days=5, embedding=axis("laser_tag")
        ),
    }


def test_us26_s1_recommendations_from_interests_and_history(
    client, session_factory, organizer_id, ranked
):
    headers, me = user(client, "deniz@example.com", interests=["hiking", "board_games"])
    # An earlier laser tag game: history pulls the laser tag listing above the concert.
    joined = add_listing(
        session_factory, organizer_id, "laser_tag", days=3, embedding=axis("laser_tag")
    )
    add_request(session_factory, joined, me, S.APPROVED)

    body = recommend(client, headers)

    assert body["basis"] == "interests_and_history"
    assert ids(body) == [
        ranked["hiking"],  # interests first; equal scores in start-time order
        ranked["board_games"],
        ranked["laser_tag"],  # like the joined activity
        ranked["concert"],
    ]


def test_us26_s2_new_user_without_history(client, ranked):
    headers, _ = user(client, "deniz@example.com", interests=["hiking", "board_games"])

    body = recommend(client, headers)

    # FR-40: interests only. Laser tag and the concert are equally far: by start time.
    assert body["basis"] == "interests"
    assert ids(body) == [
        ranked["hiking"],
        ranked["board_games"],
        ranked["concert"],
        ranked["laser_tag"],
    ]


def test_only_approved_participations_are_history(client, session_factory, organizer_id, ranked):
    headers, me = user(client, "deniz@example.com", interests=["hiking"])
    pending = add_listing(session_factory, organizer_id, "laser_tag", embedding=axis("laser_tag"))
    add_request(session_factory, pending, me, S.PENDING)

    assert recommend(client, headers)["basis"] == "interests"


# --- US-26-S3, FR-39.2: excluded listings --------------------------------------------


@pytest.fixture
def control(session_factory, organizer_id, category_vectors):
    """An eligible listing next to the excluded one, so that an empty answer is not enough."""
    return add_listing(session_factory, organizer_id, "hiking", days=1, embedding=axis("hiking"))


@pytest.mark.parametrize(
    "fields",
    [
        {"status": ListingStatus.FULL},
        {"status": ListingStatus.CANCELLED},
        {"status": ListingStatus.COMPLETED},
        {"status": ListingStatus.DRAFT},
        {"moderation_status": ModerationStatus.UNDER_REVIEW},
        {"moderation_status": ModerationStatus.REMOVED},
    ],
    ids=["full", "cancelled", "completed", "draft", "under_review", "removed"],
)
def test_us26_s3_listing_that_is_not_open_or_not_visible(
    client, session_factory, organizer_id, control, fields
):
    headers, _ = user(client, "deniz@example.com", interests=["hiking"])
    excluded = add_listing(session_factory, organizer_id, embedding=axis("hiking"), **fields)

    assert ids(recommend(client, headers)) == [control]
    assert excluded != control


def test_us26_s3_started_listing(client, session_factory, organizer_id, control, clock):
    headers, _ = user(client, "deniz@example.com", interests=["hiking"])
    # Still "open" in the database: the background job has not refreshed it yet.
    add_listing(session_factory, organizer_id, days=0.5, embedding=axis("hiking"))
    clock.advance(hours=13)

    assert ids(recommend(client, headers)) == [control]


def test_us26_s3_own_listing(client, session_factory, control):
    headers, me = user(client, "deniz@example.com", interests=["hiking"])
    add_listing(session_factory, me, embedding=axis("hiking"))

    assert ids(recommend(client, headers)) == [control]


@pytest.mark.parametrize(
    "status",
    [S.PENDING, S.APPROVED, S.WAITLISTED, S.OFFERED, S.REJECTED, S.REMOVED],
)
def test_us26_s3_listing_with_a_request_of_mine(
    client, session_factory, organizer_id, control, status
):
    """Active requests (FR-22) and refusals: the user cannot send a new request to them."""
    headers, me = user(client, "deniz@example.com", interests=["hiking"])
    listing = add_listing(session_factory, organizer_id, embedding=axis("hiking"))
    add_request(session_factory, listing, me, status)

    assert ids(recommend(client, headers)) == [control]


@pytest.mark.parametrize("status", [S.WITHDRAWN, S.EXPIRED])
def test_listing_with_a_request_that_can_be_sent_again(
    client, session_factory, organizer_id, control, status
):
    headers, me = user(client, "deniz@example.com", interests=["hiking"])
    listing = add_listing(session_factory, organizer_id, days=2, embedding=axis("hiking"))
    add_request(session_factory, listing, me, status)

    assert ids(recommend(client, headers)) == [control, listing]


@pytest.fixture
def universities(session_factory):
    itu, bogazici = uuid.uuid4(), uuid.uuid4()
    with session_factory() as db:
        db.add(University(id=itu, name="İstanbul Teknik Üniversitesi"))
        db.add(University(id=bogazici, name="Boğaziçi Üniversitesi"))
        db.commit()
    return itu, bogazici


def verify(session_factory, user_id, university_id) -> None:
    with session_factory() as db:
        db.get(User, user_id).verified_university_id = university_id
        db.commit()


@pytest.mark.parametrize("verified", [False, True])
def test_us26_s3_verified_students_only(
    client, session_factory, organizer_id, control, universities, verified
):
    headers, me = user(client, "deniz@example.com", interests=["hiking"])
    if verified:
        verify(session_factory, me, universities[0])
    listing = add_listing(
        session_factory,
        organizer_id,
        days=2,
        embedding=axis("hiking"),
        audience=Audience.VERIFIED_STUDENTS,
    )

    assert ids(recommend(client, headers)) == ([control, listing] if verified else [control])


@pytest.mark.parametrize("university", [None, "other", "same"])
def test_us26_s3_one_university_only(
    client, session_factory, organizer_id, control, universities, university
):
    itu, bogazici = universities
    headers, me = user(client, "deniz@example.com", interests=["hiking"])
    if university is not None:
        verify(session_factory, me, itu if university == "same" else bogazici)
    listing = add_listing(
        session_factory,
        organizer_id,
        days=2,
        embedding=axis("hiking"),
        audience=Audience.ONE_UNIVERSITY,
        restricted_university_id=itu,
    )

    expected = [control, listing] if university == "same" else [control]
    assert ids(recommend(client, headers)) == expected


@pytest.mark.parametrize("member", [False, True])
def test_us26_s3_club_members_only(
    client, session_factory, organizer_id, control, universities, member
):
    headers, me = user(client, "deniz@example.com", interests=["hiking"])
    club_id = uuid.uuid4()
    now = datetime(2026, 11, 20, tzinfo=UTC)
    with session_factory() as db:
        db.add(
            Club(
                id=club_id,
                name="İTÜ Dağcılık",
                name_key="itu dagcilik",
                university_id=universities[0],
                description="Dağcılık kulübü",
                status="active",
                created_at=now,
                updated_at=now,
            )
        )
        if member:
            db.add(ClubMember(club_id=club_id, user_id=me, role="member", created_at=now))
        db.commit()
    listing = add_listing(
        session_factory,
        organizer_id,
        days=2,
        embedding=axis("hiking"),
        audience=Audience.CLUB_MEMBERS,
        club_id=club_id,
    )

    body = recommend(client, headers)

    assert ids(body) == ([control, listing] if member else [control])
    if member:
        assert body["items"][1]["club"] == {
            "id": str(club_id),
            "name": "İTÜ Dağcılık",
            "logoUrl": None,
        }


@pytest.mark.parametrize("direction", ["i_blocked", "blocked_me"])
def test_us26_s3_listing_of_a_blocked_user(
    client, session_factory, organizer_id, category_vectors, direction
):
    """A listing created by a user I blocked (or who blocked me) is not recommended."""
    headers, me = user(client, "deniz@example.com", interests=["hiking"])
    other_headers, other = user(client, "other@example.com", name="Can Engelli")
    control = add_listing(session_factory, organizer_id, days=1, embedding=axis("hiking"))
    blocked = add_listing(session_factory, other, days=2, embedding=axis("hiking"))
    assert ids(recommend(client, headers)) == [control, blocked]

    blocker, target = (headers, other) if direction == "i_blocked" else (other_headers, me)
    response = client.put(f"{API}/users/{target}/block", headers=blocker)
    assert response.status_code == 204, response.text

    assert ids(recommend(client, headers)) == [control]


# --- UC-16 exceptions, ordering, limit --------------------------------------------------


def test_uc16_e1_no_interests_gives_an_empty_list(client, ranked):
    headers, _ = user(client, "deniz@example.com")

    # The client sees the empty interest list on the user's own profile (PO decision).
    assert recommend(client, headers) == {"basis": "interests", "items": []}


def test_uc16_e2_no_suitable_listing_gives_an_empty_list(
    client, session_factory, organizer_id, category_vectors
):
    headers, _ = user(client, "deniz@example.com", interests=["hiking"])
    add_listing(session_factory, organizer_id, status=ListingStatus.FULL, embedding=axis("hiking"))

    assert recommend(client, headers) == {"basis": "interests", "items": []}


def test_listings_without_embedding_come_last_and_only_in_interest_categories(
    client, session_factory, organizer_id, category_vectors
):
    headers, _ = user(client, "deniz@example.com", interests=["hiking"])
    unrelated = add_listing(
        session_factory, organizer_id, "concert", days=6, embedding=axis("concert")
    )
    late = add_listing(session_factory, organizer_id, "hiking", days=3)
    early = add_listing(session_factory, organizer_id, "hiking", days=1)
    add_listing(session_factory, organizer_id, "board_games", days=1)  # no embedding, no interest

    # #58: scored listings first (even an unrelated one), then the unscored by start time.
    assert ids(recommend(client, headers)) == [unrelated, early, late]


def test_without_any_vectors_interest_listings_come_by_start_time(
    client, session_factory, organizer_id
):
    """The embedding job has not run yet (no category vectors): category fallback (NFR-11)."""
    headers, _ = user(client, "deniz@example.com", interests=["hiking"])
    late = add_listing(session_factory, organizer_id, "hiking", days=3, embedding=axis("hiking"))
    early = add_listing(session_factory, organizer_id, "hiking", days=1)
    add_listing(session_factory, organizer_id, "concert", days=1, embedding=axis("concert"))

    assert ids(recommend(client, headers)) == [early, late]


def test_vectors_of_another_model_count_as_missing_until_the_job_replaces_them(
    client, session_factory, organizer_id, clock
):
    """#90 review: vectors of two models cannot be compared. After GEMINI_EMBEDDING_MODEL
    changes, category, listing and history vectors of the old model are not used (category
    fallback) until the background job has made them again with the new model."""
    headers, me = user(client, "deniz@example.com", interests=["hiking"])
    # Old-model vectors that would rank the concert first if they were used.
    hiking = add_listing(session_factory, organizer_id, "hiking", days=3, embedding=axis("concert"))
    concert = add_listing(
        session_factory, organizer_id, "concert", days=1, embedding=axis("hiking")
    )
    joined = add_listing(
        session_factory, organizer_id, "board_games", days=2, embedding=axis("concert")
    )
    add_request(session_factory, joined, me, S.APPROVED)
    with session_factory() as db:
        for listing_id in (hiking, concert, joined):
            db.get(ListingEmbedding, listing_id).model = "old-model"
        for key in CATEGORY_KEYS:
            db.add(
                CategoryEmbedding(
                    category_id=category_id_for(key),
                    embedding=axis(key),
                    model="old-model",
                    updated_at=clock.now(),
                )
            )
        db.commit()

    # No vector of the current model yet: interest listings by start time.
    body = recommend(client, headers)
    assert body["basis"] == "interests_and_history"
    assert ids(body) == [hiking]

    with session_factory() as db:
        listing_embeddings.refresh(db, FakeEmbedder(), clock.now())

    # The job made every vector again with the current model: hiking first, then the concert.
    assert ids(recommend(client, headers)) == [hiking, concert]


def test_at_most_10_recommendations(client, session_factory, organizer_id, category_vectors):
    headers, _ = user(client, "deniz@example.com", interests=["hiking"])
    listings = [
        add_listing(session_factory, organizer_id, days=1 + n / 10, embedding=axis("hiking"))
        for n in range(12)
    ]

    assert ids(recommend(client, headers)) == listings[:10]


def test_items_are_listing_summaries(client, session_factory, organizer_id, category_vectors):
    headers, _ = user(client, "deniz@example.com", interests=["hiking"])
    listing_id = add_listing(
        session_factory, organizer_id, days=8, embedding=axis("hiking"), title="Belgrad yürüyüşü"
    )

    [item] = recommend(client, headers)["items"]

    assert item == {
        "id": str(listing_id),
        "title": "Belgrad yürüyüşü",
        "category": {"id": item["category"]["id"], "name": "Hiking"},
        "startTime": "2026-11-28T12:00:00+03:00",
        "durationMinutes": 120,
        "publicArea": item["publicArea"],
        "distanceKm": None,
        "capacity": 8,
        "placesLeft": 7,
        "waitlistOnly": False,
        "minParticipants": None,
        "participantCount": 1,
        "difficulty": "beginner",
        "cost": {"type": "free", "amountPerPerson": None, "currency": None},
        "joinMode": "approval_required",
        "audience": "everyone",
        "status": "open",
        "organizer": {
            "id": str(organizer_id),
            "displayName": "Ece Organizatör",
            "photoUrl": None,
            "verifiedStudent": None,
            "trust": item["organizer"]["trust"],
        },
        "club": None,
    }
    assert item["publicArea"]["district"] == "Sarıyer"
    # No exact meeting point in a summary (FR-13).
    assert "exactLocation" not in item


def test_sign_in_is_required(client):
    assert_problem(client.get(RECOMMENDATIONS), 401, "UNAUTHENTICATED")
