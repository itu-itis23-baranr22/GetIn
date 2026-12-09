"""Kulüp testleri (#40). Moderasyon paneli testlerinin fixture'larını kullanır: kulüp, gerçek
akıştaki gibi doğrulanmış öğrencinin başvurusu ve moderatörün onayıyla kurulur."""

import uuid

import pytest

from app.models.university import University

from ..moderation_panel import conftest as panel_fixtures
from ..moderation_panel.conftest import (
    API,
    LISTINGS,
    PASSWORD,
    act,
    assert_problem,
    joined,
    new_listing,
    notification_types,
)
from ..participation.conftest import join

client = panel_fixtures.client
clock = panel_fixtures.clock
session_factory = panel_fixtures.session_factory
seed_categories = panel_fixtures.seed_categories
keyword_moderation = panel_fixtures.keyword_moderation
people = panel_fixtures.people
moderator = panel_fixtures.moderator

__all__ = [
    "API",
    "LISTINGS",
    "PASSWORD",
    "act",
    "assert_problem",
    "join",
    "joined",
    "new_listing",
    "notification_types",
]

CLUBS = f"{API}/clubs"


@pytest.fixture
def itu(session_factory) -> uuid.UUID:
    university_id = uuid.uuid4()
    with session_factory() as db:
        db.add(University(id=university_id, name="İstanbul Teknik Üniversitesi"))
        db.commit()
    return university_id


def user_id(client, headers) -> str:
    return client.get(f"{API}/users/me", headers=headers).json()["id"]


def request_club(client, headers, university_id, name="İTÜ Dağcılık Kulübü") -> dict:
    response = client.post(
        CLUBS,
        json={
            "name": name,
            "universityId": str(university_id),
            "description": "Hafta sonu yürüyüşleri, kamp ve tırmanış eğitimleri.",
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def approve_club(client, moderator, club_id) -> None:
    response = client.post(
        f"{API}/moderation/club-requests/{club_id}/decision",
        json={"decision": "approve"},
        headers=moderator,
    )
    assert response.status_code == 200, response.text


@pytest.fixture
def ayse(people, itu) -> dict[str, str]:
    """İTÜ'de doğrulanmış öğrenci, kulübün kurucusu (SC-06)."""
    headers = people.add("Ayşe")
    people.verify_student("Ayşe", itu)
    return headers


@pytest.fixture
def club(client, ayse, itu, moderator) -> dict:
    """Onaylanmış kulüp; tek yöneticisi Ayşe."""
    created = request_club(client, ayse, itu)
    approve_club(client, moderator, created["id"])
    return get_club(client, created["id"])


def get_club(client, club_id, headers=None) -> dict:
    response = client.get(f"{CLUBS}/{club_id}", headers=headers or {})
    assert response.status_code == 200, response.text
    return response.json()


def ask(client, headers, club_id, message=None):
    body = {"message": message} if message is not None else None
    return client.post(f"{CLUBS}/{club_id}/membership-requests", json=body, headers=headers)


def asked(client, headers, club_id, message=None) -> dict:
    response = ask(client, headers, club_id, message)
    assert response.status_code == 201, response.text
    return response.json()


def decide(client, headers, club_id, request_id, action):
    return client.post(
        f"{CLUBS}/{club_id}/membership-requests/{request_id}/{action}", headers=headers
    )


def requests_of(client, headers, club_id, **params):
    return client.get(f"{CLUBS}/{club_id}/membership-requests", params=params, headers=headers)


def members_of(client, headers, club_id) -> list[tuple[str, str]]:
    response = client.get(f"{CLUBS}/{club_id}/members", headers=headers)
    assert response.status_code == 200, response.text
    return [(item["user"]["displayName"], item["role"]) for item in response.json()["items"]]


def set_role(client, headers, club_id, member_id, role):
    return client.patch(
        f"{CLUBS}/{club_id}/members/{member_id}", json={"role": role}, headers=headers
    )


def remove(client, headers, club_id, member_id):
    return client.delete(f"{CLUBS}/{club_id}/members/{member_id}", headers=headers)


def leave(client, headers, club_id):
    return client.delete(f"{CLUBS}/{club_id}/members/me", headers=headers)


def add_member(client, people, admin, club_id, name, role="member") -> dict[str, str]:
    """Kullanıcıyı açar ve üyelik isteği ile kabul üzerinden kulübe alır. Yönetici olacaksa önce
    kulübün üniversitesinde doğrulanır (#110)."""
    headers = people.add(name)
    request = asked(client, headers, club_id)
    assert decide(client, admin, club_id, request["id"], "accept").status_code == 200
    if role == "admin":
        university_id = uuid.UUID(get_club(client, club_id)["university"]["id"])
        people.verify_student(name, university_id)
        assert set_role(client, admin, club_id, user_id(client, headers), role).status_code == 200
    return headers


def club_event(client, headers, club_id, **overrides) -> dict:
    return new_listing(client, headers, clubId=club_id, **overrides)


def events_of(client, club_id, headers=None, **params) -> dict:
    response = client.get(LISTINGS, params={"clubId": club_id, **params}, headers=headers or {})
    assert response.status_code == 200, response.text
    return response.json()


def delete_account(client, headers) -> None:
    response = client.request(
        "DELETE", f"{API}/users/me", json={"password": PASSWORD}, headers=headers
    )
    assert response.status_code == 204, response.text
