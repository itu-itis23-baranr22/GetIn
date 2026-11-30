"""US-15 (FR-16, FR-17.1) kabul testleri: resmi kulüp etkinlikleri, yalnızca üyelere açık
etkinlikler ve üyelik bitince ne olduğu (tests/features/t07_clubs.feature)."""

import uuid

import pytest

from app.models.listing import ListingStatus
from app.services import listing_service

from ..listings.conftest import create_listing, field_errors
from ..participation.conftest import listing as get_listing
from .conftest import (
    API,
    LISTINGS,
    act,
    add_member,
    approve_club,
    asked,
    assert_problem,
    club_event,
    decide,
    delete_account,
    events_of,
    get_club,
    join,
    joined,
    leave,
    new_listing,
    remove,
    request_club,
    set_role,
    user_id,
)


def patch(client, headers, listing_id, **body):
    return client.patch(f"{LISTINGS}/{listing_id}", json=body, headers=headers)


def status_of(client, headers, request_id) -> str:
    items = client.get(f"{API}/users/me/join-requests", headers=headers).json()["items"]
    return next(item["status"] for item in items if item["id"] == request_id)


# ───────── US-15 ─────────


def test_us15_s1_official_event_badge(client, people, ayse, club):
    event = club_event(client, ayse, club["id"])

    badge = {"id": club["id"], "name": "İTÜ Dağcılık Kulübü", "logoUrl": None}
    assert event["club"] == badge
    assert get_listing(client, event["id"], people.add("Veli"))["club"] == badge
    # Kulüp adına yayımlanmayan ilanda rozet yok.
    assert new_listing(client, ayse)["club"] is None


def test_us15_s2_members_only_event(client, people, ayse, club):
    mert = add_member(client, people, ayse, club["id"], "Mert")
    event = club_event(client, ayse, club["id"], audience="club_members")

    problem = assert_problem(
        join(client, people.add("Veli"), event["id"]), 403, "RESTRICTED_LISTING"
    )
    assert "members of the club" in problem["detail"]
    assert join(client, mert, event["id"]).status_code == 201


def test_us15_s3_event_on_the_club_page(client, people, ayse, club):
    later = club_event(client, ayse, club["id"], startTime="2026-11-30T09:00:00+03:00")
    sooner = club_event(client, ayse, club["id"], audience="club_members")
    new_listing(client, ayse)  # kulüp etkinliği değil

    for headers in ({}, people.add("Veli")):
        page = events_of(client, club["id"], headers)
        assert [item["id"] for item in page["items"]] == [sooner["id"], later["id"]]
        assert page["totalItems"] == 2
    [first, _] = page["items"]
    assert first["club"]["name"] == "İTÜ Dağcılık Kulübü"
    assert first["distanceKm"] is None
    # Özet görünümde tam buluşma noktası yok (FR-13).
    assert "exactLocation" not in first
    assert "Neşet Suyu" not in str(first)


def test_us15_s3_hidden_events_are_not_on_the_club_page(
    client, clock, session_factory, ayse, club, moderator
):
    cancelled = club_event(client, ayse, club["id"])
    client.post(f"{LISTINGS}/{cancelled['id']}/cancel", headers=ayse)
    flagged = club_event(client, ayse, club["id"], description="siktir git")
    assert get_listing(client, flagged["id"], ayse)["status"] == "under_review"
    started = club_event(client, ayse, club["id"], startTime="2026-11-20T15:00:00+03:00")
    assert [item["id"] for item in events_of(client, club["id"])["items"]] == [started["id"]]

    clock.advance(hours=6)

    assert events_of(client, club["id"]) == {
        "page": 1,
        "pageSize": 20,
        "totalItems": 0,
        "items": [],
    }


def test_us15_s3_full_event_stays_listed_and_pages_work(client, people, ayse, club):
    mert = people.add("Mert")
    event = club_event(client, ayse, club["id"], capacity=2, joinMode="open")
    joined(client, mert, event["id"])
    club_event(client, ayse, club["id"], startTime="2026-11-30T09:00:00+03:00")

    first = events_of(client, club["id"], page=1, pageSize=1)
    second = events_of(client, club["id"], page=2, pageSize=1)

    assert (first["totalItems"], first["items"][0]["waitlistOnly"]) == (2, True)
    assert first["items"][0]["placesLeft"] == 0
    assert second["items"][0]["waitlistOnly"] is False


def test_events_need_a_club_id_until_discovery_exists(client):
    assert list(field_errors(client.get(LISTINGS))) == ["clubId"]
    assert events_of(client, uuid.uuid4())["items"] == []


# ───────── kim yayımlayabilir ─────────


@pytest.mark.parametrize("who", ["member", "visitor", "moderator"])
def test_only_administrators_publish_for_the_club(client, people, ayse, club, moderator, who):
    headers = {
        "member": lambda: add_member(client, people, ayse, club["id"], "Mert"),
        "visitor": lambda: people.add("Veli"),
        "moderator": lambda: moderator,
    }[who]()

    assert_problem(create_listing(client, headers, clubId=club["id"]), 403, "FORBIDDEN")
    assert events_of(client, club["id"])["items"] == []


def test_pending_or_unknown_club_cannot_publish(client, ayse, itu, club):
    pending = request_club(client, ayse, itu, "İTÜ Satranç Kulübü")

    for club_id in (pending["id"], str(uuid.uuid4())):
        response = create_listing(client, ayse, clubId=club_id)
        assert field_errors(response) == {"clubId": "This club does not exist."}


def test_members_only_needs_a_club(client, ayse, club):
    assert list(field_errors(create_listing(client, ayse, audience="club_members"))) == ["audience"]


def test_members_only_cannot_also_name_a_university(client, ayse, itu, club):
    response = create_listing(
        client, ayse, clubId=club["id"], audience="club_members", restrictedUniversityId=str(itu)
    )

    assert list(field_errors(response)) == ["restrictedUniversityId"]


def test_official_event_can_be_limited_to_one_university(client, people, ayse, itu, club):
    """SC-06: kulüp rozetli, yalnızca üniversitenin öğrencilerine açık etkinlik."""
    event = club_event(
        client, ayse, club["id"], audience="one_university", restrictedUniversityId=str(itu)
    )

    assert event["club"]["id"] == club["id"]
    assert_problem(join(client, people.add("Veli"), event["id"]), 403, "RESTRICTED_LISTING")


def test_administrator_who_lost_the_role_during_moderation_cannot_publish(
    client, people, session_factory, monkeypatch, ayse, club
):
    """Yapay zekâ denetimi saniyeler sürebilir: yöneticilik o sırada kaldırılırsa yayımlanmaz."""
    mert = add_member(client, people, ayse, club["id"], "Mert", "admin")
    mert_id = user_id(client, mert)
    moderate = listing_service._moderate

    def demote_first(*args, **kwargs):
        assert set_role(client, ayse, club["id"], mert_id, "member").status_code == 200
        return moderate(*args, **kwargs)

    monkeypatch.setattr(listing_service, "_moderate", demote_first)

    assert_problem(create_listing(client, mert, clubId=club["id"]), 403, "FORBIDDEN")


# ───────── düzenleme ─────────


def test_members_only_cannot_be_switched_by_editing(client, ayse, club):
    everyone = club_event(client, ayse, club["id"])
    members = club_event(client, ayse, club["id"], audience="club_members")

    for event, audience in ((everyone, "club_members"), (members, "everyone")):
        response = patch(client, ayse, event["id"], audience=audience)
        assert list(field_errors(response)) == ["audience"]
    # Aynı değeri göndermek ve diğer alanlar serbest.
    response = patch(client, ayse, members["id"], audience="club_members", title="Yeni başlık")
    assert response.status_code == 200, response.text
    assert (response.json()["audience"], response.json()["title"]) == (
        "club_members",
        "Yeni başlık",
    )
    response = patch(client, ayse, everyone["id"], audience="verified_students")
    assert response.json()["audience"] == "verified_students"


def test_ordinary_listing_cannot_become_members_only(client, ayse, club):
    listing = new_listing(client, ayse)

    response = patch(client, ayse, listing["id"], audience="club_members")

    assert list(field_errors(response)) == ["audience"]


# ───────── üyelik bitince (US-14-S3, FR-16.2) ─────────


@pytest.fixture
def members_only(client, ayse, club) -> dict:
    return club_event(client, ayse, club["id"], audience="club_members")


@pytest.mark.parametrize("how", ["removed", "left"])
def test_us14_s3_former_member_cannot_join_members_only_events(
    client, people, ayse, club, members_only, how
):
    mert = add_member(client, people, ayse, club["id"], "Mert")
    if how == "removed":
        assert remove(client, ayse, club["id"], user_id(client, mert)).status_code == 204
    else:
        assert leave(client, mert, club["id"]).status_code == 204

    assert_problem(join(client, mert, members_only["id"]), 403, "RESTRICTED_LISTING")


def test_former_members_unanswered_request_is_withdrawn_without_penalty(
    client, people, ayse, club, members_only
):
    mert = add_member(client, people, ayse, club["id"], "Mert")
    request = joined(client, mert, members_only["id"])
    open_event = club_event(client, ayse, club["id"])
    open_request = joined(client, mert, open_event["id"])

    remove(client, ayse, club["id"], user_id(client, mert))

    assert status_of(client, mert, request["id"]) == "withdrawn"
    assert_problem(act(client, ayse, request["id"], "approve"), 409, "INVALID_REQUEST_STATE")
    # Herkese açık etkinlikteki isteği kalır.
    assert status_of(client, mert, open_request["id"]) == "pending"


def test_former_members_approved_place_is_kept(client, people, ayse, club, members_only):
    mert = add_member(client, people, ayse, club["id"], "Mert")
    request = joined(client, mert, members_only["id"])
    act(client, ayse, request["id"], "approve")

    remove(client, ayse, club["id"], user_id(client, mert))

    assert status_of(client, mert, request["id"]) == "approved"


def test_former_members_offer_goes_to_the_next_person(client, people, ayse, club):
    event = club_event(
        client, ayse, club["id"], audience="club_members", capacity=2, joinMode="open"
    )
    mert, deniz, veli = (
        add_member(client, people, ayse, club["id"], name) for name in ("Mert", "Deniz", "Veli")
    )
    place = joined(client, mert, event["id"])
    waiting = [joined(client, person, event["id"])["id"] for person in (deniz, veli)]
    act(client, mert, place["id"], "withdraw")
    assert status_of(client, deniz, waiting[0]) == "offered"

    leave(client, deniz, club["id"])

    assert status_of(client, deniz, waiting[0]) == "withdrawn"
    assert status_of(client, veli, waiting[1]) == "offered"


def test_events_of_other_clubs_are_not_touched(client, people, ayse, itu, club, moderator):
    other = request_club(client, ayse, itu, "İTÜ Satranç Kulübü")
    approve_club(client, moderator, other["id"])
    mert = add_member(client, people, ayse, club["id"], "Mert")
    request = asked(client, mert, other["id"])
    decide(client, ayse, other["id"], request["id"], "accept")
    event = club_event(client, ayse, other["id"], audience="club_members")
    place = joined(client, mert, event["id"])

    leave(client, mert, club["id"])

    assert status_of(client, mert, place["id"]) == "pending"


def test_event_of_a_former_administrator_stays_official(client, people, ayse, club):
    mert = add_member(client, people, ayse, club["id"], "Mert", "admin")
    event = club_event(client, mert, club["id"])

    leave(client, mert, club["id"])

    assert get_listing(client, event["id"])["club"]["id"] == club["id"]
    assert get_club(client, club["id"])["memberCount"] == 1


def test_account_deletion_cancels_the_administrators_events(
    client, people, session_factory, ayse, club
):
    add_member(client, people, ayse, club["id"], "Mert")
    event = club_event(client, ayse, club["id"])

    delete_account(client, ayse)

    assert events_of(client, club["id"])["items"] == []
    assert get_listing(client, event["id"])["status"] == ListingStatus.CANCELLED.value
