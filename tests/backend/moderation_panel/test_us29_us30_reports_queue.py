"""US-29 (FR-47) ve US-30 (FR-48, FR-49) kabul testleri: şikayet ve moderasyon kuyruğu
(tests/features/t15_moderation_panel.feature)."""

from sqlalchemy import text

from .conftest import (
    API,
    LISTINGS,
    QUEUE,
    assert_problem,
    audit_actions,
    decide,
    joined,
    new_listing,
    notification_types,
    posted,
    queue,
    report,
)


def board_with_message(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, joinMode="open")
    ali = people.add("Ali")
    joined(client, ali, item["id"])
    message = posted(client, ali, item["id"], "Herkes çok yavaş, sinir bozucu.")
    return organizer, ali, item, message


def test_us29_s1_submit_a_report(client, people, moderator):
    organizer, _, _, message = board_with_message(client, people)

    response = report(client, organizer, "message", message["id"], "harassment", "Kaba bir dil.")

    assert response.status_code == 201, response.text
    assert response.json()["status"] == "open"
    item = queue(client, moderator)[0]
    assert item["kind"] == "report"
    assert item["reason"] == "harassment"
    assert item["subject"] == {
        "type": "message",
        "id": message["id"],
        "preview": "Herkes çok yavaş, sinir bozucu.",
    }
    assert item["concernedUser"]["displayName"] == "Ali"
    assert item["reportCount"] == 1
    assert item["availableActions"] == ["restore", "remove", "suspend", "ban"]


def test_us29_s2_duplicate_report(client, people, moderator):
    organizer = people.add("Ece")
    item = new_listing(client, organizer)
    ali, veli = people.add("Ali"), people.add("Veli")
    assert report(client, ali, "listing", item["id"], "fake_listing").status_code == 201

    body = assert_problem(report(client, ali, "listing", item["id"], "spam"), 409, "ALREADY_EXISTS")
    assert "already been received" in body["detail"]
    # Başka bir kullanıcının şikayeti aynı kuyruk öğesine eklenir.
    assert report(client, veli, "listing", item["id"], "spam").status_code == 201
    items = queue(client, moderator)
    assert len(items) == 1 and items[0]["reportCount"] == 2


def test_report_a_user(client, people, moderator):
    ali = people.add("Ali")
    veli = people.add("Veli")
    veli_id = client.get(f"{API}/users/me", headers=veli).json()["id"]

    assert report(client, ali, "user", veli_id, "unsafe_behaviour").status_code == 201

    item = queue(client, moderator)[0]
    assert item["subject"]["type"] == "user" and item["subject"]["preview"] == "Veli"
    assert item["availableActions"] == ["restore", "suspend", "ban"]


def test_invalid_reports(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer)
    stranger = people.add("Veli")

    assert_problem(report(client, organizer, "listing", item["id"]), 422, "VALIDATION_FAILED")
    assert_problem(
        report(client, stranger, "listing", "00000000-0000-4000-8000-000000000000"),
        404,
        "NOT_FOUND",
    )
    assert_problem(
        report(client, stranger, "listing", item["id"], "nonsense"), 422, "VALIDATION_FAILED"
    )
    assert_problem(report(client, {}, "listing", item["id"]), 401, "UNAUTHENTICATED")


def test_only_board_members_can_report_a_message(client, people):
    _, _, _, message = board_with_message(client, people)

    response = report(client, people.add("Veli"), "message", message["id"])

    assert_problem(response, 404, "NOT_FOUND")


def test_us30_s1_one_queue_ordered_by_date(client, people, moderator, clock):
    organizer = people.add("Ece")
    flagged = new_listing(client, organizer, title="Salak ilan", description="Salak olan gelmesin.")
    clock.advance(minutes=1)
    reported = new_listing(client, organizer, title="Sahte ilan")
    report(client, people.add("Ali"), "listing", reported["id"], "fake_listing")

    items = queue(client, moderator)

    assert [(i["kind"], i["subject"]["id"]) for i in items] == [
        ("flagged_content", flagged["id"]),
        ("report", reported["id"]),
    ]
    assert items[0]["reason"] == "harassment_or_hate"
    assert items[0]["concernedUser"]["displayName"] == "Ece"
    assert [i["kind"] for i in queue(client, moderator, kind="report")] == ["report"]


def test_flagged_content_is_queued_once(client, people, moderator, session_factory):
    """İçerik başına tek açık kayıt: yeniden işaretlenen içerik aynı kaydı günceller."""
    organizer = people.add("Ece")
    item = new_listing(client, organizer, description="Salak olan gelmesin.")
    client.patch(
        f"{LISTINGS}/{item['id']}",
        json={"description": "Aptal olan da gelmesin."},
        headers=organizer,
    )

    assert len(queue(client, moderator)) == 1
    with session_factory() as db:
        assert db.execute(text("SELECT COUNT(*) FROM moderation_cases")).scalar_one() == 1


def test_us30_s2_restore_content(client, people, moderator):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, description="Salak rakiplerimizi geçelim!")
    other = people.add("Ali")
    assert client.get(f"{LISTINGS}/{item['id']}", headers=other).status_code == 404
    case = queue(client, moderator)[0]

    response = decide(client, moderator, case["id"], "restore", "Yanlış alarm.")

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "resolved"
    assert response.json()["decision"] == "restore"
    assert client.get(f"{LISTINGS}/{item['id']}", headers=other).json()["status"] == "open"
    assert queue(client, moderator) == []
    assert [i["id"] for i in queue(client, moderator, status="resolved")] == [case["id"]]
    assert "content_restored" in notification_types(client, organizer)
    assert audit_actions(client, moderator) == ["restore"]


def test_decided_case_cannot_be_decided_again(client, people, moderator):
    organizer = people.add("Ece")
    new_listing(client, organizer, description="Salak olan gelmesin.")
    case = queue(client, moderator)[0]
    decide(client, moderator, case["id"], "restore")

    assert_problem(decide(client, moderator, case["id"], "remove"), 409, "INVALID_REQUEST_STATE")


def test_user_report_is_closed_with_restore(client, people, moderator):
    ali, veli = people.add("Ali"), people.add("Veli")
    veli_id = client.get(f"{API}/users/me", headers=veli).json()["id"]
    report(client, ali, "user", veli_id)
    case = queue(client, moderator)[0]

    assert_problem(decide(client, moderator, case["id"], "remove"), 409, "INVALID_REQUEST_STATE")
    assert decide(client, moderator, case["id"], "restore", "İhlal yok.").status_code == 200


def test_us03_moderation_is_for_moderators_only(client, people):
    participant = people.add("Ali")

    assert_problem(client.get(QUEUE, headers=participant), 403, "FORBIDDEN")
    assert_problem(client.get(QUEUE), 401, "UNAUTHENTICATED")
    assert_problem(
        decide(client, participant, "00000000-0000-4000-8000-000000000000", "remove"),
        403,
        "FORBIDDEN",
    )
    assert_problem(client.get(f"{API}/moderation/audit-log", headers=participant), 403, "FORBIDDEN")
