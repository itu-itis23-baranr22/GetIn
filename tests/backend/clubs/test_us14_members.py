"""US-14 (FR-15) ve US-34 (FR-17) kabul testleri: üyelik istekleri, üyeler, yöneticiler, kulüp
sayfası ve listesi (tests/features/t07_clubs.feature)."""

import uuid

import pytest

from app.models.university import University

from .conftest import (
    API,
    CLUBS,
    add_member,
    approve_club,
    ask,
    asked,
    assert_problem,
    club_event,
    decide,
    delete_account,
    events_of,
    get_club,
    leave,
    members_of,
    notification_types,
    remove,
    request_club,
    requests_of,
    set_role,
    user_id,
)

# ───────── US-14: üye yönetimi ─────────


def test_us14_s1_accept_a_membership_request(client, people, ayse, club):
    mert = people.add("Mert")
    request = asked(client, mert, club["id"], "Merhaba, katılmak istiyorum.")

    response = decide(client, ayse, club["id"], request["id"], "accept")

    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["status"], body["clubId"]) == ("accepted", club["id"])
    assert body["decidedAt"] is not None
    assert members_of(client, ayse, club["id"]) == [("Ayşe", "admin"), ("Mert", "member")]
    assert get_club(client, club["id"])["memberCount"] == 2
    assert get_club(client, club["id"], mert)["viewer"] == {
        "role": "member",
        "membershipRequestStatus": "accepted",
    }


def test_us14_reject_a_membership_request(client, people, ayse, club):
    mert = people.add("Mert")
    request = asked(client, mert, club["id"])

    assert decide(client, ayse, club["id"], request["id"], "reject").json()["status"] == "rejected"

    assert members_of(client, ayse, club["id"]) == [("Ayşe", "admin")]
    assert get_club(client, club["id"], mert)["viewer"] == {
        "role": "none",
        "membershipRequestStatus": "rejected",
    }
    # Reddedilen kullanıcı yeniden isteyebilir.
    assert asked(client, mert, club["id"])["status"] == "pending"


def test_us14_s2_appointed_administrator_can_publish_and_manage(client, people, ayse, itu, club):
    mert = add_member(client, people, ayse, club["id"], "Mert")
    people.verify_student("Mert", itu)

    response = set_role(client, ayse, club["id"], user_id(client, mert), "admin")

    assert response.status_code == 200, response.text
    assert response.json()["role"] == "admin"
    assert response.json()["user"]["displayName"] == "Mert"
    assert club_event(client, mert, club["id"])["club"]["id"] == club["id"]
    assert requests_of(client, mert, club["id"]).status_code == 200


def test_us14_s3_removed_member_is_no_longer_listed(client, people, ayse, club):
    mert = add_member(client, people, ayse, club["id"], "Mert")

    assert remove(client, ayse, club["id"], user_id(client, mert)).status_code == 204

    assert members_of(client, ayse, club["id"]) == [("Ayşe", "admin")]
    # Kabul edilmiş eski isteği artık geçerli değil: yeniden isteyebilir.
    assert get_club(client, club["id"], mert)["viewer"] == {
        "role": "none",
        "membershipRequestStatus": None,
    }
    assert asked(client, mert, club["id"])["status"] == "pending"


def test_us14_s4_regular_member_cannot_change_the_member_list(client, people, ayse, club):
    mert = add_member(client, people, ayse, club["id"], "Mert")
    deniz = add_member(client, people, ayse, club["id"], "Deniz")
    request = asked(client, people.add("Veli"), club["id"])
    deniz_id, mert_id = user_id(client, deniz), user_id(client, mert)

    for response in (
        requests_of(client, mert, club["id"]),
        decide(client, mert, club["id"], request["id"], "accept"),
        decide(client, mert, club["id"], request["id"], "reject"),
        remove(client, mert, club["id"], deniz_id),
        set_role(client, mert, club["id"], mert_id, "admin"),
    ):
        assert_problem(response, 403, "FORBIDDEN")
    assert len(members_of(client, ayse, club["id"])) == 3


@pytest.mark.parametrize("outsider", ["visitor", "moderator"])
def test_us14_s4_others_cannot_change_the_member_list(
    client, people, ayse, club, moderator, outsider
):
    headers = moderator if outsider == "moderator" else people.add("Veli")
    ayse_id = user_id(client, ayse)

    assert_problem(requests_of(client, headers, club["id"]), 403, "FORBIDDEN")
    assert_problem(remove(client, headers, club["id"], ayse_id), 403, "FORBIDDEN")
    assert_problem(set_role(client, headers, club["id"], ayse_id, "member"), 403, "FORBIDDEN")


def test_us14_s5_last_administrator_cannot_go(client, people, ayse, club):
    add_member(client, people, ayse, club["id"], "Mert")
    ayse_id = user_id(client, ayse)

    for response in (
        set_role(client, ayse, club["id"], ayse_id, "member"),
        remove(client, ayse, club["id"], ayse_id),
        leave(client, ayse, club["id"]),
    ):
        problem = assert_problem(response, 409, "LAST_ADMIN")
        assert "at least one administrator" in problem["detail"]
    assert members_of(client, ayse, club["id"])[0] == ("Ayşe", "admin")


def test_us14_s5_with_two_administrators_one_can_go(client, people, ayse, club):
    mert = add_member(client, people, ayse, club["id"], "Mert", "admin")
    ayse_id, mert_id = user_id(client, ayse), user_id(client, mert)

    assert set_role(client, mert, club["id"], ayse_id, "member").json()["role"] == "member"
    assert_problem(set_role(client, mert, club["id"], mert_id, "member"), 409, "LAST_ADMIN")
    # Düşürülen yönetici artık yönetemez.
    assert_problem(requests_of(client, ayse, club["id"]), 403, "FORBIDDEN")
    assert leave(client, ayse, club["id"]).status_code == 204
    assert members_of(client, mert, club["id"]) == [("Mert", "admin")]


def test_members_are_listed_administrators_first_then_by_join_date(
    client, people, clock, ayse, club
):
    for name, role in (("Mert", "member"), ("Deniz", "admin"), ("Veli", "member")):
        clock.advance(minutes=1)
        add_member(client, people, ayse, club["id"], name, role)

    assert members_of(client, ayse, club["id"]) == [
        ("Ayşe", "admin"),
        ("Deniz", "admin"),
        ("Mert", "member"),
        ("Veli", "member"),
    ]
    page = client.get(
        f"{CLUBS}/{club['id']}/members", params={"page": 2, "pageSize": 3}, headers=ayse
    ).json()
    assert (page["page"], page["pageSize"], page["totalItems"]) == (2, 3, 4)
    assert [item["user"]["displayName"] for item in page["items"]] == ["Veli"]


def test_leaving_and_unknown_members(client, people, ayse, club):
    mert = add_member(client, people, ayse, club["id"], "Mert")
    stranger = user_id(client, people.add("Veli"))

    assert leave(client, mert, club["id"]).status_code == 204
    assert_problem(leave(client, mert, club["id"]), 409, "NOT_A_MEMBER")
    assert_problem(remove(client, ayse, club["id"], stranger), 404, "NOT_FOUND")
    assert_problem(set_role(client, ayse, club["id"], stranger, "admin"), 404, "NOT_FOUND")
    assert_problem(remove(client, ayse, club["id"], uuid.uuid4()), 404, "NOT_FOUND")


def test_unknown_role_is_refused(client, people, ayse, club):
    mert = add_member(client, people, ayse, club["id"], "Mert")

    response = set_role(client, ayse, club["id"], user_id(client, mert), "owner")

    assert_problem(response, 422, "VALIDATION_FAILED")


def test_a_request_is_decided_once_and_only_in_its_own_club(
    client, people, ayse, itu, club, moderator
):
    other = request_club(client, ayse, itu, "İTÜ Satranç Kulübü")
    approve_club(client, moderator, other["id"])
    request = asked(client, people.add("Mert"), club["id"])

    assert_problem(decide(client, ayse, other["id"], request["id"], "accept"), 404, "NOT_FOUND")
    assert decide(client, ayse, club["id"], request["id"], "accept").status_code == 200
    for action in ("accept", "reject"):
        assert_problem(
            decide(client, ayse, club["id"], request["id"], action), 409, "INVALID_REQUEST_STATE"
        )
    assert_problem(decide(client, ayse, club["id"], uuid.uuid4(), "accept"), 404, "NOT_FOUND")


# ───────── US-34: kulüp sayfası ve üyelik isteği ─────────


def test_us34_s1_club_page(client, people, ayse, club):
    add_member(client, people, ayse, club["id"], "Mert")
    event = club_event(client, ayse, club["id"], title="Gece yürüyüşü")

    page = get_club(client, club["id"])  # giriş yapmadan

    assert page["description"] == "Hafta sonu yürüyüşleri, kamp ve tırmanış eğitimleri."
    assert page["memberCount"] == 2
    assert page["viewer"] == {"role": "none", "membershipRequestStatus": None}
    assert [item["id"] for item in events_of(client, club["id"])["items"]] == [event["id"]]


def test_us34_s2_request_reaches_the_administrators(client, people, clock, ayse, club):
    deniz = add_member(client, people, ayse, club["id"], "Deniz", "admin")
    member = add_member(client, people, ayse, club["id"], "Veli")
    mert = people.add("Mert")
    clock.advance(minutes=1)

    request = asked(client, mert, club["id"], "  Merhaba!  ")

    assert request["status"] == "pending"
    assert request["message"] == "Merhaba!"
    assert request["user"]["displayName"] == "Mert"
    assert request["decidedAt"] is None
    for admin in (ayse, deniz):
        [note, *_] = client.get(f"{API}/notifications", headers=admin).json()["items"]
        assert note["type"] == "membership_request_received"
        assert note["body"] == 'Mert "İTÜ Dağcılık Kulübü" kulübüne üye olmak istiyor.'
        assert note["target"]["clubId"] == club["id"]
    assert "membership_request_received" not in notification_types(client, member)
    assert get_club(client, club["id"], mert)["viewer"]["membershipRequestStatus"] == "pending"


def test_us34_request_needs_sign_in_and_no_open_request_or_membership(client, people, ayse, club):
    mert = people.add("Mert")

    assert_problem(ask(client, {}, club["id"]), 401, "UNAUTHENTICATED")
    request = asked(client, mert, club["id"])
    assert_problem(ask(client, mert, club["id"]), 409, "MEMBERSHIP_ALREADY_REQUESTED")
    decide(client, ayse, club["id"], request["id"], "accept")
    assert_problem(ask(client, mert, club["id"]), 409, "ALREADY_MEMBER")
    assert_problem(ask(client, ayse, club["id"]), 409, "ALREADY_MEMBER")


@pytest.mark.parametrize("length,status", [(300, 201), (301, 422)])
def test_us34_message_length(client, people, club, length, status):
    assert ask(client, people.add("Mert"), club["id"], "x" * length).status_code == status


def test_us34_blank_message_is_empty(client, people, club):
    assert asked(client, people.add("Mert"), club["id"], "   ")["message"] is None


def test_requests_are_listed_oldest_first_and_filtered(client, people, clock, ayse, club):
    ids = []
    for name in ("Mert", "Deniz", "Veli"):
        clock.advance(minutes=1)
        ids.append(asked(client, people.add(name), club["id"])["id"])
    decide(client, ayse, club["id"], ids[1], "reject")

    everything = requests_of(client, ayse, club["id"]).json()
    pending = requests_of(client, ayse, club["id"], status="pending").json()
    second = requests_of(client, ayse, club["id"], page=2, pageSize=2).json()

    assert [item["id"] for item in everything["items"]] == ids
    assert [item["id"] for item in pending["items"]] == [ids[0], ids[2]]
    assert (second["totalItems"], [item["id"] for item in second["items"]]) == (3, [ids[2]])
    assert requests_of(client, ayse, club["id"], status="maybe").status_code == 422


def test_pending_club_takes_no_members(client, people, ayse, itu, moderator):
    pending = request_club(client, ayse, itu)

    # Başkaları kulübü görmez; başvuran ve moderatör görür ama kulüp henüz aktif değil.
    assert_problem(ask(client, people.add("Mert"), pending["id"]), 404, "NOT_FOUND")
    for headers in (ayse, moderator):
        assert_problem(ask(client, headers, pending["id"]), 409, "INVALID_REQUEST_STATE")
    assert_problem(ask(client, ayse, uuid.uuid4()), 404, "NOT_FOUND")


def test_members_need_sign_in(client, club):
    assert_problem(client.get(f"{CLUBS}/{club['id']}/members"), 401, "UNAUTHENTICATED")


# ───────── kulüp listesi ─────────


def test_only_active_clubs_are_listed_by_name_and_search_ignores_turkish_letters(
    client, ayse, itu, club, moderator
):
    chess = request_club(client, ayse, itu, "İTÜ Satranç Kulübü")
    approve_club(client, moderator, chess["id"])
    request_club(client, ayse, itu, "İTÜ Bekleyen Kulüp")

    def names(**params):
        response = client.get(CLUBS, params=params)
        assert response.status_code == 200, response.text
        return [item["name"] for item in response.json()["items"]]

    assert names() == ["İTÜ Dağcılık Kulübü", "İTÜ Satranç Kulübü"]
    assert names(q="DAGCILIK") == ["İTÜ Dağcılık Kulübü"]
    assert names(q="satranç") == ["İTÜ Satranç Kulübü"]
    assert names(q="%") == []
    assert names(universityId=str(itu)) == ["İTÜ Dağcılık Kulübü", "İTÜ Satranç Kulübü"]
    assert names(universityId=str(uuid.uuid4())) == []
    page = client.get(CLUBS, params={"page": 2, "pageSize": 1}).json()
    assert (page["totalItems"], len(page["items"])) == (2, 1)


# ───────── hesap silme (FR-06.1, FR-15.5) ─────────


def test_deleted_last_administrator_is_followed_by_the_oldest_member(
    client, people, clock, ayse, itu, club
):
    for name in ("Mert", "Deniz"):
        clock.advance(minutes=1)
        add_member(client, people, ayse, club["id"], name)
        people.verify_student(name, itu)

    delete_account(client, ayse)

    assert members_of(client, people.h("Mert"), club["id"]) == [
        ("Mert", "admin"),
        ("Deniz", "member"),
    ]


def test_deleting_one_of_two_administrators_changes_no_roles(client, people, ayse, club):
    add_member(client, people, ayse, club["id"], "Mert")
    add_member(client, people, ayse, club["id"], "Deniz", "admin")

    delete_account(client, ayse)

    assert members_of(client, people.h("Deniz"), club["id"]) == [
        ("Deniz", "admin"),
        ("Mert", "member"),
    ]


def test_club_without_members_closes_and_its_name_is_free_again(
    client, people, ayse, itu, club, moderator
):
    asked(client, people.add("Mert"), club["id"])

    delete_account(client, ayse)

    assert_problem(client.get(f"{CLUBS}/{club['id']}"), 404, "NOT_FOUND")
    assert client.get(CLUBS).json()["items"] == []
    people.verify_student("Mert", itu)
    again = request_club(client, people.h("Mert"), itu)
    approve_club(client, moderator, again["id"])


def test_deleted_users_requests_disappear(client, people, clock, ayse, club):
    mert = people.add("Mert")
    clock.advance(minutes=1)
    request = asked(client, mert, club["id"], "Kişisel mesaj")

    delete_account(client, mert)

    assert requests_of(client, ayse, club["id"]).json()["items"] == []
    assert_problem(decide(client, ayse, club["id"], request["id"], "accept"), 404, "NOT_FOUND")
    # Yöneticinin bildirimi kalır, adı taşımaz (FR-06.1).
    [note, *_] = client.get(f"{API}/notifications", headers=ayse).json()["items"]
    assert note["body"].startswith("Deleted user ")


# ───────── yönetici doğrulanmış öğrencidir (UT-05, FR-14.1; #110) ─────────


@pytest.fixture
def boun(session_factory) -> uuid.UUID:
    university_id = uuid.uuid4()
    with session_factory() as db:
        db.add(University(id=university_id, name="Boğaziçi Üniversitesi"))
        db.commit()
    return university_id


def test_only_a_verified_student_of_the_clubs_university_becomes_administrator(
    client, people, ayse, itu, boun, club
):
    mert = add_member(client, people, ayse, club["id"], "Mert")
    mert_id = user_id(client, mert)

    # Doğrulanmamış üye yönetici yapılamaz.
    problem = assert_problem(
        set_role(client, ayse, club["id"], mert_id, "admin"), 409, "NOT_VERIFIED_STUDENT"
    )
    assert "verified students of the club's university" in problem["detail"]
    # Başka üniversitede doğrulanmış olmak da yetmez.
    people.verify_student("Mert", boun)
    assert_problem(
        set_role(client, ayse, club["id"], mert_id, "admin"), 409, "NOT_VERIFIED_STUDENT"
    )
    assert members_of(client, ayse, club["id"]) == [("Ayşe", "admin"), ("Mert", "member")]

    people.verify_student("Mert", itu)
    response = set_role(client, ayse, club["id"], mert_id, "admin")

    assert response.status_code == 200, response.text
    assert response.json()["role"] == "admin"


def test_unverified_member_can_still_be_set_to_member(client, people, ayse, club):
    """Kural yalnızca yönetici yapmayı sınırlar; üye rolü değişmeden kalabilir."""
    mert = add_member(client, people, ayse, club["id"], "Mert")

    response = set_role(client, ayse, club["id"], user_id(client, mert), "member")

    assert response.status_code == 200, response.text
    assert response.json()["role"] == "member"


def test_deleted_last_administrator_is_followed_by_the_oldest_verified_member(
    client, people, clock, ayse, itu, boun, club
):
    for name in ("Mert", "Veli", "Deniz", "Ece"):
        clock.advance(minutes=1)
        add_member(client, people, ayse, club["id"], name)
    people.verify_student("Veli", boun)  # başka üniversite: sayılmaz
    people.verify_student("Deniz", itu)
    people.verify_student("Ece", itu)

    delete_account(client, ayse)

    assert members_of(client, people.h("Mert"), club["id"]) == [
        ("Deniz", "admin"),
        ("Mert", "member"),
        ("Veli", "member"),
        ("Ece", "member"),
    ]


def test_club_without_verified_members_closes_like_a_club_without_members(
    client, people, clock, ayse, itu, boun, moderator, club
):
    for name in ("Mert", "Veli"):
        clock.advance(minutes=1)
        add_member(client, people, ayse, club["id"], name)
    people.verify_student("Veli", boun)
    asked(client, people.add("Deniz"), club["id"])

    delete_account(client, ayse)

    assert_problem(client.get(f"{CLUBS}/{club['id']}"), 404, "NOT_FOUND")
    assert client.get(CLUBS).json()["items"] == []
    # Adı yeniden kullanılabilir.
    people.verify_student("Deniz", itu)
    again = request_club(client, people.h("Deniz"), itu)
    approve_club(client, moderator, again["id"])
