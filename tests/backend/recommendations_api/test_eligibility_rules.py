"""The audience rule (FR-09, FR-16) lives in participation_service in two forms: a Python check
for a join request and an SQL condition for lists (recommendations, later discovery). Both
must give the same answer for every listing and user."""

import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from app.models.club import Club, ClubMember
from app.models.listing import Audience, Listing
from app.models.university import University
from app.models.user import User
from app.services import participation_service

from .conftest import API, add_listing, assert_problem, user

NOW = datetime(2026, 11, 20, tzinfo=UTC)


@pytest.fixture
def world(client, session_factory, organizer_id):
    itu, bogazici, club = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    with session_factory() as db:
        db.add(University(id=itu, name="İTÜ"))
        db.add(University(id=bogazici, name="Boğaziçi"))
        db.add(
            Club(
                id=club,
                name="Dağcılık",
                name_key="dagcilik",
                university_id=itu,
                description="Kulüp",
                status="active",
                created_at=NOW,
                updated_at=NOW,
            )
        )
        db.commit()
    listings = [
        add_listing(session_factory, organizer_id, audience=Audience.EVERYONE),
        add_listing(session_factory, organizer_id, audience=Audience.VERIFIED_STUDENTS),
        add_listing(
            session_factory,
            organizer_id,
            audience=Audience.ONE_UNIVERSITY,
            restricted_university_id=itu,
        ),
        add_listing(session_factory, organizer_id, audience=Audience.CLUB_MEMBERS, club_id=club),
    ]
    users = {}
    for name, university, member in [
        ("unverified", None, False),
        ("itu", itu, False),
        ("bogazici", bogazici, False),
        ("member", itu, True),
        ("unverified_member", None, True),
    ]:
        headers, user_id = user(client, f"{name}@example.com")
        with session_factory() as db:
            db.get(User, user_id).verified_university_id = university
            if member:
                db.add(ClubMember(club_id=club, user_id=user_id, role="member", created_at=NOW))
            db.commit()
        users[name] = (headers, user_id)
    return listings, users


def test_python_and_sql_audience_rules_agree(session_factory, world):
    listings, users = world
    with session_factory() as db:
        for _, user_id in users.values():
            person = db.get(User, user_id)
            clubs = participation_service.member_club_ids(db, user_id)
            in_sql = set(
                db.scalars(
                    select(Listing.id).where(
                        Listing.id.in_(listings),
                        participation_service.audience_condition(person, clubs),
                    )
                )
            )
            in_python = {
                listing_id
                for listing_id in listings
                if participation_service.audience_allows(db.get(Listing, listing_id), person, clubs)
            }
            assert in_sql == in_python, person.email


@pytest.mark.parametrize(
    "who,allowed",
    [
        ("unverified", [True, False, False, False]),
        ("itu", [True, True, True, False]),
        ("bogazici", [True, True, False, False]),
        ("member", [True, True, True, True]),
        ("unverified_member", [True, False, False, True]),
    ],
)
def test_audience_rule(session_factory, world, who, allowed):
    listings, users = world
    with session_factory() as db:
        person = db.get(User, users[who][1])
        clubs = participation_service.member_club_ids(db, person.id)
        result = [
            participation_service.audience_allows(db.get(Listing, listing_id), person, clubs)
            for listing_id in listings
        ]
    assert result == allowed


@pytest.mark.parametrize("who,status", [("itu", 403), ("member", 201)])
def test_fr16_only_club_members_can_join_a_club_members_listing(client, world, who, status):
    listings, users = world
    club_listing = listings[3]

    response = client.post(f"{API}/listings/{club_listing}/join-requests", headers=users[who][0])

    if status == 403:
        body = assert_problem(response, 403, "RESTRICTED_LISTING")
        assert body["detail"] == "This activity is only open to members of the club."
    else:
        assert response.status_code == 201, response.text
