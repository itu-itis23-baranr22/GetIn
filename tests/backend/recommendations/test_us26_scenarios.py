"""Acceptance tests of US-26 (tests/features/t12_recommendations.feature)."""
import pytest

from app.recommendations import Audience, HistoryItem, ListingStatus, ResultStatus

from .conftest import NOW, listing, user


def test_us26_s1_ranked_by_interests_and_history(service):
    # Interest: hiking. History: two laser tag activities. Both shape the ranking;
    # with HISTORY_WEIGHT 0.2 the interest counts more than the history.
    me = user(history=(HistoryItem("laser_tag"), HistoryItem("laser_tag")))
    candidates = [
        listing("board", "board_games", embedding=[0.0, 1.0, 0.0]),
        listing("laser", "laser_tag", embedding=[0.0, 0.0, 1.0]),
        listing("hike", "hiking", embedding=[1.0, 0.0, 0.0]),
        listing("hike_laser", "hiking", embedding=[0.95, 0.0, 0.31]),
    ]

    result = service.recommend(me, candidates, NOW)

    assert result.status is ResultStatus.OK
    ids = [r.listing_id for r in result.items]
    assert ids[0] == "hike_laser"           # matches both interest and history best
    assert ids.index("hike") < ids.index("laser")   # the interest counts more
    assert ids.index("laser") < ids.index("board")  # the history still counts
    scores = [r.score for r in result.items]
    assert scores == sorted(scores, reverse=True)


def test_us26_s1_at_most_ten(service):
    candidates = [listing(f"l{i}", embedding=[1.0, 0.0, 0.0], days=1 + i) for i in range(15)]

    result = service.recommend(user(), candidates, NOW)

    assert len(result.items) == 10
    # Equal scores: the earlier activity comes first.
    assert [r.listing_id for r in result.items] == [f"l{i}" for i in range(10)]


def test_us26_s2_new_user_uses_interests_only(service):
    me = user(interest_category_ids=frozenset({"board_games"}), history=())
    candidates = [
        listing("hike", "hiking", embedding=[1.0, 0.0, 0.0]),
        listing("board", "board_games", embedding=[0.0, 1.0, 0.0]),
    ]

    result = service.recommend(me, candidates, NOW)

    assert [r.listing_id for r in result.items][0] == "board"
    assert service.user_vector(me) == pytest.approx([0.0, 1.0, 0.0])


@pytest.mark.parametrize("excluded,me", [
    (listing("x", capacity=3, approved_count=2), user()),                         # full
    (listing("x", capacity=3, approved_count=1, offered_count=1), user()),        # full by an offer
    (listing("x", days=-1), user()),                                              # started
    (listing("x", organizer_id="me"), user()),                                    # own listing
    (listing("x"), user(participated_listing_ids=frozenset({"x"}))),             # already joined
    (listing("x", organizer_id="bob"), user(blocked_user_ids=frozenset({"bob"}))),
    (listing("x", organizer_id="bob"), user(blocked_by_user_ids=frozenset({"bob"}))),
    (listing("x", audience=Audience.VERIFIED_STUDENTS), user()),                 # cannot join
    (listing("x", audience=Audience.ONE_UNIVERSITY, restricted_university_id="itu"),
     user(verified_university_id="bogazici")),
    (listing("x", audience=Audience.CLUB_MEMBERS, club_id="c1"), user()),
])
def test_us26_s3_excluded_listings(service, excluded, me):
    candidates = [excluded, listing("ok", embedding=[1.0, 0.0, 0.0])]

    result = service.recommend(me, candidates, NOW)

    assert [r.listing_id for r in result.items] == ["ok"]


@pytest.mark.parametrize("status", [s for s in ListingStatus if s is not ListingStatus.OPEN],
                         ids=lambda s: s.value)
def test_us26_s3_only_open_listings_are_recommended(service, status):
    candidates = [listing("x", status=status, embedding=[1.0, 0.0, 0.0]),
                  listing("ok", status=ListingStatus.OPEN, embedding=[1.0, 0.0, 0.0])]

    result = service.recommend(user(), candidates, NOW)

    assert [r.listing_id for r in result.items] == ["ok"]


def test_us26_s3_restricted_listing_is_shown_to_users_who_may_join(service):
    me = user(verified_university_id="itu", club_ids=frozenset({"c1"}))
    candidates = [
        listing("a", audience=Audience.VERIFIED_STUDENTS),
        listing("b", audience=Audience.ONE_UNIVERSITY, restricted_university_id="itu"),
        listing("c", audience=Audience.CLUB_MEMBERS, club_id="c1"),
    ]

    result = service.recommend(me, candidates, NOW)

    assert {r.listing_id for r in result.items} == {"a", "b", "c"}


def test_uc16_e1_no_suitable_listings(service):
    result = service.recommend(user(), [listing("x", status=ListingStatus.CANCELLED)], NOW)
    assert result.status is ResultStatus.NO_LISTINGS and result.items == []


@pytest.mark.parametrize("history", [(), (HistoryItem("laser_tag"),)], ids=["no_history", "history"])
def test_uc16_e2_no_interests_selected(service, history):
    # The user is asked to select interests, also when they have joined activities before.
    me = user(interest_category_ids=frozenset(), history=history)

    result = service.recommend(me, [listing("x", "laser_tag", embedding=[0.0, 0.0, 1.0])], NOW)

    assert result.status is ResultStatus.NO_INTERESTS and result.items == []
