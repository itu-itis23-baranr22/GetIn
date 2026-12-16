"""US-31 (FR-49, FR-50), US-44 ve US-41-S3 (FR-46) kabul testleri: içerik kaldırma, askıya alma,
ban, yeniden açma ve anahtar kelimeler; NFR-20 işlem kaydı
(tests/features/t15_moderation_panel.feature, t05_school_email_verification.feature)."""

from datetime import timedelta

import pytest

from app.schemas.common import ISTANBUL

from .conftest import (
    API,
    LISTINGS,
    PASSWORD,
    assert_problem,
    audit_actions,
    board,
    decide,
    joined,
    login,
    new_listing,
    notification_types,
    posted,
    queue,
    read,
    report,
)


def user_id(client, headers) -> str:
    return client.get(f"{API}/users/me", headers=headers).json()["id"]


def suspend(client, moderator, target_id, **body):
    body.setdefault("reason", "Tekrarlanan kural ihlali.")
    return client.put(
        f"{API}/moderation/users/{target_id}/suspension", json=body, headers=moderator
    )


def test_us31_s1_remove_a_listing(client, people, moderator):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, joinMode="open", description="Salak olan gelmesin.")
    case = queue(client, moderator)[0]
    report(client, people.add("Veli"), "listing", item["id"], "harassment")

    response = decide(client, moderator, case["id"], "remove", "Hakaret içeriyor.")

    assert response.status_code == 200, response.text
    assert client.get(f"{LISTINGS}/{item['id']}", headers=people.h("Veli")).status_code == 404
    assert client.get(f"{LISTINGS}/{item['id']}").status_code == 404
    seen = client.get(f"{LISTINGS}/{item['id']}", headers=organizer).json()
    assert seen["moderationStatus"] == "removed"
    notes = client.get(f"{API}/notifications", headers=organizer).json()["items"]
    removed = [n for n in notes if n["type"] == "content_removed"]
    assert len(removed) == 1 and "Hakaret içeriyor." in removed[0]["body"]
    # Aynı ilanın şikayet kaydı da kapanır.
    assert queue(client, moderator) == []


def test_removing_a_listing_notifies_its_participants(client, people, moderator):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, joinMode="open")
    ali = people.add("Ali")
    joined(client, ali, item["id"])
    report(client, people.add("Veli"), "listing", item["id"], "fake_listing")

    decide(client, moderator, queue(client, moderator)[0]["id"], "remove", "Sahte ilan.")

    assert "listing_removed" in notification_types(client, ali)
    assert client.get(f"{LISTINGS}/{item['id']}", headers=ali).status_code == 404


def test_remove_a_message(client, people, moderator, clock):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, joinMode="open")
    ali = people.add("Ali")
    joined(client, ali, item["id"])
    message = posted(client, ali, item["id"], "Reklam: indirimli ürünler burada")
    synced = read(client, organizer, item["id"])["syncedAt"]
    report(client, organizer, "message", message["id"], "spam")
    clock.advance(seconds=1)

    decide(client, moderator, queue(client, moderator)[0]["id"], "remove", "Reklam.")

    seen = read(client, organizer, item["id"])["items"][0]
    assert seen["moderationStatus"] == "removed" and seen["body"] is None
    assert "content_removed" in notification_types(client, ali)
    changes = read(client, organizer, item["id"], changedSince=synced)["items"]
    assert [m["id"] for m in changes] == [message["id"]]


def test_us31_s2_suspend_a_user_for_7_days(client, people, moderator, clock):
    kaan = people.add("Kaan")
    item = new_listing(
        client,
        kaan,
        joinMode="open",
        startTime=(clock.current + timedelta(days=3)).astimezone(ISTANBUL).isoformat(),
    )
    ali = people.add("Ali")
    joined(client, ali, item["id"])
    until = (clock.current + timedelta(days=7)).astimezone(ISTANBUL).isoformat()

    response = suspend(client, moderator, user_id(client, kaan), type="temporary", until=until)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "suspended" and body["cancelledListings"] == 1
    # Giriş yapamaz; açık oturumu da kapanır.
    refused = assert_problem(login(client, email="kaan@example.com"), 403, "ACCOUNT_SUSPENDED")
    assert "suspended until" in refused["detail"]
    assert_problem(client.get(f"{API}/users/me", headers=kaan), 403, "ACCOUNT_SUSPENDED")
    # Yaklaşan ilanı iptal edildi, katılımcıya bildirildi.
    assert client.get(f"{LISTINGS}/{item['id']}").json()["status"] == "cancelled"
    assert "listing_cancelled" in notification_types(client, ali)
    # Süre bitince giriş yapabilir.
    clock.advance(days=7)
    assert login(client, email="kaan@example.com").status_code == 200


def test_wrong_password_does_not_reveal_the_suspension(client, people, moderator, clock):
    kaan = people.add("Kaan")
    suspend(client, moderator, user_id(client, kaan), type="permanent")

    assert_problem(
        login(client, email="kaan@example.com", password="wrong-pass"), 401, "INVALID_CREDENTIALS"
    )


def test_us31_s3_ban_a_user_and_us44_addresses(client, people, moderator):
    kaan = people.add("Kaan")
    kaan_id = user_id(client, kaan)

    body = suspend(client, moderator, kaan_id, type="permanent").json()

    assert body["status"] == "banned" and body["until"] is None
    refused = assert_problem(login(client, email="kaan@example.com"), 403, "ACCOUNT_SUSPENDED")
    assert "banned" in refused["detail"]
    assert "ban" in audit_actions(client, moderator)


def test_us31_s4_reinstate_a_user(client, people, moderator):
    kaan = people.add("Kaan")
    kaan_id = user_id(client, kaan)
    suspend(client, moderator, kaan_id, type="permanent")

    response = client.post(
        f"{API}/moderation/users/{kaan_id}/reinstatement",
        json={"reason": "  İtiraz haklı bulundu.  "},
        headers=moderator,
    )

    assert response.status_code == 204
    token = login(client, email="kaan@example.com", password=PASSWORD).json()["accessToken"]
    assert "account_reinstated" in notification_types(client, {"Authorization": f"Bearer {token}"})
    assert set(audit_actions(client, moderator)) == {"ban", "reinstate"}
    entries = client.get(f"{API}/moderation/audit-log", headers=moderator).json()["items"]
    reinstate_entry = next(entry for entry in entries if entry["action"] == "reinstate")
    assert reinstate_entry["targetType"] == "user"
    assert reinstate_entry["targetId"] == kaan_id
    assert reinstate_entry["reason"] == "İtiraz haklı bulundu."
    assert reinstate_entry["moderator"]["displayName"] == "Moderatör"


@pytest.mark.parametrize("payload", [{}, {"reason": ""}, {"reason": "   "}, {"reason": "a" * 501}])
def test_reinstate_requires_valid_reason(client, people, moderator, payload):
    """NFR-20: gerekçesiz veya sınırı aşan geri açma 422 döner; hesap yasaklı kalır."""
    kaan = people.add("Kaan")
    kaan_id = user_id(client, kaan)
    suspend(client, moderator, kaan_id, type="permanent")

    response = client.post(
        f"{API}/moderation/users/{kaan_id}/reinstatement", json=payload, headers=moderator
    )

    assert_problem(response, 422, "VALIDATION_FAILED")
    assert_problem(login(client, email="kaan@example.com"), 403, "ACCOUNT_SUSPENDED")
    assert audit_actions(client, moderator) == ["ban"]


def test_us44_banned_address_cannot_register_again(client, people, moderator, session_factory):
    from sqlalchemy import text

    from ..auth.conftest import register

    kaan = people.add("Kaan")
    kaan_id = user_id(client, kaan)
    suspend(client, moderator, kaan_id, type="permanent")
    with session_factory() as db:  # hesap silinse de (US-44-S4)
        db.execute(text("DELETE FROM users WHERE email = 'kaan@example.com'"))
        db.commit()

    assert_problem(register(client, email="KAAN@example.com"), 409, "EMAIL_BANNED")


def test_invalid_suspensions(client, people, moderator, clock):
    kaan_id = user_id(client, people.add("Kaan"))
    moderator_id = user_id(client, moderator)
    past = (clock.current - timedelta(days=1)).astimezone(ISTANBUL).isoformat()

    assert_problem(suspend(client, moderator, kaan_id, type="temporary"), 422, "VALIDATION_FAILED")
    assert_problem(
        suspend(client, moderator, kaan_id, type="temporary", until=past), 422, "VALIDATION_FAILED"
    )
    assert_problem(
        suspend(client, moderator, moderator_id, type="permanent"), 409, "INVALID_REQUEST_STATE"
    )
    assert_problem(
        suspend(client, moderator, "00000000-0000-4000-8000-000000000000", type="permanent"),
        404,
        "NOT_FOUND",
    )


def test_us41_s3_moderation_keywords(client, people, moderator):
    """Otomatik sınıflandırma yokken moderatörün eklediği kelime hemen kullanılır (FR-46)."""
    organizer = people.add("Ece")
    added = client.post(
        f"{API}/moderation/keywords",
        json={"keyword": "Çakma Bilet", "category": "spam"},
        headers=moderator,
    )
    assert added.status_code == 201, added.text

    flagged = new_listing(client, organizer, description="Çakma bilet satıyorum, ucuz!")
    assert flagged["moderationStatus"] == "under_review"

    assert_problem(
        client.post(
            f"{API}/moderation/keywords",
            json={"keyword": "çakma bilet", "category": "spam"},
            headers=moderator,
        ),
        409,
        "ALREADY_EXISTS",
    )
    keyword_id = added.json()["id"]
    assert (
        client.delete(f"{API}/moderation/keywords/{keyword_id}", headers=moderator).status_code
        == 204
    )
    clean = new_listing(
        client, organizer, title="Başka ilan", description="Çakma bilet satıyorum, ucuz!"
    )
    assert clean["moderationStatus"] == "visible"
    assert set(audit_actions(client, moderator)) == {"keyword_add", "keyword_remove"}


def test_keyword_list_is_paginated(client, moderator):
    page = client.get(
        f"{API}/moderation/keywords", params={"pageSize": 5}, headers=moderator
    ).json()

    assert page["pageSize"] == 5 and len(page["items"]) == 5
    assert page["totalItems"] > 5  # varsayılan liste


def test_nfr20_domain_changes_are_logged(client, moderator, clock):
    response = client.post(
        f"{API}/moderation/university-domains",
        json={"domain": "boun.edu.tr", "universityName": "Boğaziçi Üniversitesi"},
        headers=moderator,
    )
    assert response.status_code == 201, response.text
    clock.advance(seconds=1)  # en yeni önce sıralamasını görmek için
    client.delete(f"{API}/moderation/university-domains/{response.json()['id']}", headers=moderator)

    log = client.get(f"{API}/moderation/audit-log", headers=moderator).json()["items"]
    assert [(e["action"], e["reason"]) for e in log] == [
        ("domain_remove", "boun.edu.tr"),
        ("domain_add", "boun.edu.tr"),
    ]
    assert log[0]["moderator"]["displayName"] == "Moderatör"


def test_board_access_is_not_affected_by_reports(client, people):
    """Şikayet içeriği gizlemez; yalnızca moderatör kararı gizler."""
    organizer = people.add("Ece")
    item = new_listing(client, organizer, joinMode="open")
    ali = people.add("Ali")
    joined(client, ali, item["id"])
    message = posted(client, ali, item["id"], "Selam")

    report(client, organizer, "message", message["id"], "spam")

    assert client.get(board(item["id"]), headers=organizer).json()["items"][0]["body"] == "Selam"


def test_suspension_does_not_cancel_an_already_removed_listing(client, people, moderator):
    kaan = people.add("Kaan")
    new_listing(client, kaan, description="Salak olan gelmesin.")
    decide(client, moderator, queue(client, moderator)[0]["id"], "remove", "Hakaret.")
    new_listing(client, kaan, title="Temiz ilan")

    body = suspend(client, moderator, user_id(client, kaan), type="permanent").json()

    assert body["cancelledListings"] == 1


@pytest.mark.parametrize(("kind", "decision"), [("temporary", "suspend"), ("permanent", "ban")])
def test_suspension_resolves_the_open_reports_about_the_user(
    client, people, moderator, clock, kind, decision
):
    kaan = people.add("Kaan")
    kaan_id = user_id(client, kaan)
    item = new_listing(client, kaan)
    ali, veli = people.add("Ali"), people.add("Veli")
    veli_id = user_id(client, veli)
    for reporter in (ali, veli):
        assert report(client, reporter, "user", kaan_id).status_code == 201
    assert report(client, ali, "listing", item["id"]).status_code == 201
    assert report(client, ali, "user", veli_id).status_code == 201
    body = {"type": kind}
    if kind == "temporary":
        body["until"] = (clock.current + timedelta(days=7)).astimezone(ISTANBUL).isoformat()

    response = suspend(client, moderator, kaan_id, **body)

    assert response.status_code == 200, response.text
    resolved = queue(client, moderator, status="resolved")
    assert [(i["subject"]["id"], i["decision"], i["decisionReason"]) for i in resolved] == [
        (kaan_id, decision, "Tekrarlanan kural ihlali.")
    ]
    assert resolved[0]["availableActions"] == [] and resolved[0]["reportCount"] == 2
    # İlan şikayeti ve başka kullanıcının şikayeti açık kalır.
    assert {i["subject"]["id"] for i in queue(client, moderator)} == {item["id"], veli_id}
    # Kayıt kapandığı için yeni şikayet yeniden kuyruğa girer.
    assert report(client, ali, "user", kaan_id).status_code == 201
