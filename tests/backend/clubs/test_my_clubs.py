"""GET /users/me/clubs (#32): üyesi ya da yöneticisi olduğum aktif kulüpler; resmi etkinlik
formu `role=admin` ile yönetici olduğum kulüpleri buradan alır (FR-16)."""

import uuid

from app.models.club import Club, ClubStatus

from .conftest import (
    API,
    add_member,
    approve_club,
    asked,
    assert_problem,
    decide,
    request_club,
)

MY_CLUBS = f"{API}/users/me/clubs"


def my_clubs(client, headers, **params) -> dict:
    response = client.get(MY_CLUBS, params=params, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def names(page: dict) -> list[str]:
    return [item["name"] for item in page["items"]]


def active_club(client, moderator, founder, university_id, name) -> dict:
    created = request_club(client, founder, university_id, name)
    approve_club(client, moderator, created["id"])
    return created


def test_admin_member_and_outsider(client, people, ayse, club):
    mert = add_member(client, people, ayse, club["id"], "Mert")
    veli = people.add("Veli")

    [mine] = my_clubs(client, ayse)["items"]
    assert mine["id"] == club["id"]
    assert mine["status"] == "active"
    assert mine["memberCount"] == 2
    assert mine["viewer"]["role"] == "admin"
    assert my_clubs(client, mert)["items"][0]["viewer"]["role"] == "member"
    assert my_clubs(client, veli) == {"page": 1, "pageSize": 20, "totalItems": 0, "items": []}


def test_role_filter(client, people, ayse, itu, moderator, club):
    # Ayşe "İTÜ Dağcılık Kulübü"nün yöneticisi, Mert'in kulübünde yalnızca üye.
    mert = people.add("Mert")
    people.verify_student("Mert", itu)
    chess = active_club(client, moderator, mert, itu, "İTÜ Satranç Kulübü")
    request = asked(client, ayse, chess["id"])
    assert decide(client, mert, chess["id"], request["id"], "accept").status_code == 200

    assert names(my_clubs(client, ayse)) == ["İTÜ Dağcılık Kulübü", "İTÜ Satranç Kulübü"]
    assert names(my_clubs(client, ayse, role="admin")) == ["İTÜ Dağcılık Kulübü"]
    assert names(my_clubs(client, ayse, role="member")) == ["İTÜ Satranç Kulübü"]
    assert my_clubs(client, ayse, role="admin")["totalItems"] == 1


def test_unknown_role_is_rejected(client, ayse):
    assert client.get(MY_CLUBS, params={"role": "owner"}, headers=ayse).status_code == 422


def test_inactive_clubs_are_left_out(client, ayse, itu, club, session_factory):
    # Onay bekleyen başvuru listede yok.
    request_club(client, ayse, itu, "İTÜ Kano Kulübü")
    assert names(my_clubs(client, ayse)) == ["İTÜ Dağcılık Kulübü"]

    # Üyeliği dursa da artık aktif olmayan kulüp listede yok.
    with session_factory() as db:
        db.get(Club, uuid.UUID(club["id"])).status = ClubStatus.REJECTED.value
        db.commit()
    assert my_clubs(client, ayse, role="admin")["items"] == []


def test_requires_sign_in(client):
    assert_problem(client.get(MY_CLUBS), 401, "UNAUTHENTICATED")


def test_pagination_sorted_by_name(client, ayse, itu, moderator):
    for name in ("İTÜ Yelken Kulübü", "İTÜ Bisiklet Kulübü", "İTÜ Kano Kulübü"):
        active_club(client, moderator, ayse, itu, name)

    first = my_clubs(client, ayse, page=1, pageSize=2)
    second = my_clubs(client, ayse, page=2, pageSize=2)

    assert names(first) == ["İTÜ Bisiklet Kulübü", "İTÜ Kano Kulübü"]
    assert names(second) == ["İTÜ Yelken Kulübü"]
    assert (first["totalItems"], second["page"], second["pageSize"]) == (3, 2, 2)
    assert client.get(MY_CLUBS, params={"pageSize": 101}, headers=ayse).status_code == 422
