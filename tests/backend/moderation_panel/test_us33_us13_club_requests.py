"""US-33 (FR-51) ve US-13 (FR-14.1, FR-14.2) kabul testleri: kulüp başvurusu, moderasyon
kuyruğunda görünmesi, onay ve gerekçeli ret; FR-27.3 bildirimi ve NFR-20 işlem kaydı
(tests/features/t07_clubs.feature)."""

import uuid

import pytest

from app.models.university import University

from .conftest import API, PASSWORD, assert_problem, audit_actions, decide, queue

CLUBS = f"{API}/clubs"


@pytest.fixture
def universities(session_factory) -> tuple[uuid.UUID, uuid.UUID]:
    itu, boun = uuid.uuid4(), uuid.uuid4()
    with session_factory() as db:
        db.add(University(id=itu, name="İstanbul Teknik Üniversitesi"))
        db.add(University(id=boun, name="Boğaziçi Üniversitesi"))
        db.commit()
    return itu, boun


@pytest.fixture
def ayse(people, universities) -> dict[str, str]:
    """İTÜ'de doğrulanmış öğrenci (SC-06)."""
    headers = people.add("Ayşe")
    people.verify_student("Ayşe", universities[0])
    return headers


def request_club(client, headers, university_id, **overrides):
    body = {
        "name": "İTÜ Dağcılık Kulübü",
        "universityId": str(university_id),
        "description": "Hafta sonu yürüyüşleri, kamp ve tırmanış eğitimleri.",
    }
    body.update(overrides)
    return client.post(CLUBS, json=body, headers=headers)


def requested(client, headers, university_id, **overrides) -> dict:
    response = request_club(client, headers, university_id, **overrides)
    assert response.status_code == 201, response.text
    return response.json()


def decide_club(client, headers, club_id, decision, reason=None):
    return client.post(
        f"{API}/moderation/club-requests/{club_id}/decision",
        json={"decision": decision, "reason": reason},
        headers=headers,
    )


def notifications(client, headers) -> list[dict]:
    return client.get(f"{API}/notifications", headers=headers).json()["items"]


# ───────── US-13: kulüp başvurusu ─────────


def test_us13_s1_request_goes_to_moderators_and_stays_hidden(
    client, people, universities, ayse, moderator
):
    club = requested(client, ayse, universities[0])

    assert club["status"] == "pending"
    assert club["university"] == {
        "id": str(universities[0]),
        "name": "İstanbul Teknik Üniversitesi",
    }
    assert club["memberCount"] == 0
    assert club["logoUrl"] is None
    # Onaylanana kadar başkalarına görünmez; başvuran ve moderatör görür.
    assert_problem(client.get(f"{CLUBS}/{club['id']}"), 404, "NOT_FOUND")
    assert_problem(
        client.get(f"{CLUBS}/{club['id']}", headers=people.add("Veli")), 404, "NOT_FOUND"
    )
    assert client.get(f"{CLUBS}/{club['id']}", headers=ayse).json()["status"] == "pending"
    assert client.get(f"{CLUBS}/{club['id']}", headers=moderator).status_code == 200

    [item] = queue(client, moderator)
    assert item["kind"] == "club_request"
    assert item["subject"]["type"] == "club"
    assert item["subject"]["id"] == club["id"]
    assert item["subject"]["preview"].startswith("İTÜ Dağcılık Kulübü\n")
    assert item["concernedUser"]["displayName"] == "Ayşe"
    assert item["availableActions"] == ["approve", "reject"]
    assert [i["id"] for i in queue(client, moderator, kind="club_request")] == [item["id"]]
    assert queue(client, moderator, kind="report") == []


def test_us13_s3_unverified_user_cannot_request(client, people, universities):
    body = assert_problem(
        request_club(client, people.add("Ali"), universities[0]), 403, "NOT_VERIFIED_STUDENT"
    )
    assert "verify" in body["detail"].lower()
    assert_problem(request_club(client, {}, universities[0]), 401, "UNAUTHENTICATED")


def test_request_only_for_own_university_and_valid_fields(client, universities, ayse):
    assert_problem(request_club(client, ayse, universities[1]), 422, "VALIDATION_FAILED")
    assert_problem(request_club(client, ayse, uuid.uuid4()), 422, "VALIDATION_FAILED")
    assert_problem(request_club(client, ayse, universities[0], name="AB"), 422, "VALIDATION_FAILED")
    assert_problem(
        request_club(client, ayse, universities[0], description="Kısa"), 422, "VALIDATION_FAILED"
    )


def test_same_name_cannot_be_requested_twice_at_a_university(
    client, people, universities, ayse, moderator
):
    first = requested(client, ayse, universities[0])
    people.add("Can")
    people.verify_student("Can", universities[0])

    assert_problem(
        request_club(client, people.h("Can"), universities[0], name="itü dağcılık kulübü"),
        409,
        "ALREADY_EXISTS",
    )
    # Reddedilen ad yeniden başvurulabilir.
    decide_club(client, moderator, first["id"], "reject", "Belgeler eksik.")
    assert request_club(client, people.h("Can"), universities[0]).status_code == 201


# ───────── US-33: moderatör kararı ─────────


def test_us33_s1_approve_a_club(client, people, universities, ayse, moderator):
    club = requested(client, ayse, universities[0])

    response = decide_club(client, moderator, club["id"], "approve")

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "active"
    # US-13-S2: kulüp sayfası herkese görünür ve başvuran ilk yönetici olur.
    public = client.get(f"{CLUBS}/{club['id']}")
    assert public.status_code == 200
    assert public.json()["memberCount"] == 1
    assert public.json()["viewer"]["role"] == "none"
    assert client.get(f"{CLUBS}/{club['id']}", headers=ayse).json()["viewer"]["role"] == "admin"
    [note] = [n for n in notifications(client, ayse) if n["type"] == "club_request_decided"]
    assert note["target"]["clubId"] == club["id"]
    assert "You are now its administrator" in note["body"]

    assert queue(client, moderator) == []
    [resolved] = queue(client, moderator, status="resolved")
    assert resolved["decision"] == "approve"
    assert resolved["availableActions"] == []
    assert audit_actions(client, moderator) == ["club_approve"]


def test_us33_s2_reject_a_club_with_a_reason(client, people, universities, ayse, moderator):
    club = requested(client, ayse, universities[0])

    assert_problem(decide_club(client, moderator, club["id"], "reject"), 422, "VALIDATION_FAILED")
    assert_problem(
        decide_club(client, moderator, club["id"], "reject", "   "), 422, "VALIDATION_FAILED"
    )
    response = decide_club(client, moderator, club["id"], "reject", "Kulüp belgesi eksik.")

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "rejected"
    # Kulüp oluşmaz: başkalarına görünmez, başvuran yönetici olmaz.
    assert_problem(client.get(f"{CLUBS}/{club['id']}"), 404, "NOT_FOUND")
    mine = client.get(f"{CLUBS}/{club['id']}", headers=ayse).json()
    assert mine["status"] == "rejected"
    assert mine["memberCount"] == 0
    assert mine["viewer"]["role"] == "none"
    [note] = [n for n in notifications(client, ayse) if n["type"] == "club_request_decided"]
    assert "Kulüp belgesi eksik." in note["body"]

    [resolved] = queue(client, moderator, status="resolved")
    assert resolved["decision"] == "reject"
    assert resolved["decisionReason"] == "Kulüp belgesi eksik."
    assert audit_actions(client, moderator) == ["club_reject"]


def test_club_request_decision_rules(client, people, universities, ayse, moderator):
    club = requested(client, ayse, universities[0])
    [item] = queue(client, moderator)

    # Yalnızca moderatörler karar verir (FR-03).
    assert_problem(decide_club(client, ayse, club["id"], "approve"), 403, "FORBIDDEN")
    # Genel içerik kararı kulüp başvurusuna uygulanmaz.
    assert_problem(decide(client, moderator, item["id"], "restore"), 409, "INVALID_REQUEST_STATE")
    assert_problem(decide(client, moderator, item["id"], "remove"), 409, "INVALID_REQUEST_STATE")
    assert_problem(decide_club(client, moderator, uuid.uuid4(), "approve"), 404, "NOT_FOUND")
    assert_problem(decide_club(client, moderator, club["id"], "maybe"), 422, "VALIDATION_FAILED")

    assert decide_club(client, moderator, club["id"], "approve").status_code == 200
    assert_problem(
        decide_club(client, moderator, club["id"], "reject", "Geç kaldı."),
        409,
        "INVALID_REQUEST_STATE",
    )
    assert audit_actions(client, moderator) == ["club_approve"]


# ───────── hesap silme (FR-06.1) ─────────


def delete_account(client, headers):
    response = client.request(
        "DELETE", f"{API}/users/me", json={"password": PASSWORD}, headers=headers
    )
    assert response.status_code == 204, response.text


def test_deleting_the_account_withdraws_pending_requests_and_memberships(
    client, people, universities, ayse, moderator
):
    active = requested(client, ayse, universities[0])
    decide_club(client, moderator, active["id"], "approve")
    pending = requested(client, ayse, universities[0], name="İTÜ Satranç Kulübü")

    delete_account(client, ayse)

    # Bekleyen başvuru kuyruktan çıkar ve onaylanamaz.
    assert queue(client, moderator) == []
    assert_problem(
        decide_club(client, moderator, pending["id"], "approve"), 409, "INVALID_REQUEST_STATE"
    )
    # Başka üyesi olmayan kulüp yöneticisiz kalamaz, kapanır (FR-15.5, #40).
    assert_problem(client.get(f"{CLUBS}/{active['id']}"), 404, "NOT_FOUND")
