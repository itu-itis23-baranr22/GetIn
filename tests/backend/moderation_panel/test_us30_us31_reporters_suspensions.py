"""US-30-S1 (FR-48) şikayet edenler ve US-31-S4 (FR-50.3) askıdaki kullanıcılar listesi
(tests/features/t15_moderation_panel.feature). #52."""

import uuid
from datetime import datetime, timedelta

from sqlalchemy import event

from app.models.user import User
from app.schemas.common import ISTANBUL

from .conftest import API, PASSWORD, assert_problem, decide, new_listing, queue, report

SUSPENSIONS = f"{API}/moderation/suspensions"


def user_id(client, headers) -> str:
    return client.get(f"{API}/users/me", headers=headers).json()["id"]


def suspend(client, moderator, target_id, **body):
    body.setdefault("reason", "Tekrarlanan kural ihlali.")
    response = client.put(
        f"{API}/moderation/users/{target_id}/suspension", json=body, headers=moderator
    )
    assert response.status_code == 200, response.text
    return response


def suspended(client, moderator, **params) -> dict:
    response = client.get(SUSPENSIONS, params=params, headers=moderator)
    assert response.status_code == 200, response.text
    return response.json()


def in_days(clock, days: int) -> str:
    return (clock.current + timedelta(days=days)).astimezone(ISTANBUL).isoformat()


# ───────── şikayet edenler (US-30-S1) ─────────


def test_us30_s1_queue_shows_every_report_with_its_reporter(client, people, moderator, clock):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, title="Sahte ilan")
    veli, ayse = people.add("Veli"), people.add("Ayşe")
    report(client, veli, "listing", item["id"], "fake_listing", "Başka sitedeki reklamın kopyası.")
    clock.advance(minutes=5)
    report(client, ayse, "listing", item["id"], "spam")

    case = queue(client, moderator)[0]

    # Mevcut alanlar aynı: ilk neden ve sayı.
    assert case["reason"] == "fake_listing"
    assert case["reportCount"] == 2
    reports = case["reports"]
    assert [(r["reporter"]["displayName"], r["reason"], r["comment"]) for r in reports] == [
        ("Veli", "fake_listing", "Başka sitedeki reklamın kopyası."),
        ("Ayşe", "spam", None),
    ]
    assert reports[0]["reporter"]["id"] == user_id(client, veli)
    assert reports[0]["createdAt"] < reports[1]["createdAt"]
    assert set(reports[0]) == {"id", "reporter", "reason", "comment", "createdAt"}


def test_reports_are_empty_for_flagged_content(client, people, moderator):
    new_listing(client, people.add("Ece"), description="Salak olan gelmesin.")

    case = queue(client, moderator)[0]

    assert case["kind"] == "flagged_content"
    assert case["reports"] == [] and case["reportCount"] == 0


def test_a_deleted_reporter_is_shown_as_null(client, people, moderator):
    organizer = people.add("Ece")
    item = new_listing(client, organizer)
    veli = people.add("Veli")
    report(client, veli, "listing", item["id"], "spam")
    deleted = client.request("DELETE", f"{API}/users/me", json={"password": PASSWORD}, headers=veli)
    assert deleted.status_code == 204, deleted.text

    case = queue(client, moderator)[0]

    assert case["reportCount"] == 1
    assert case["reports"][0]["reporter"] is None
    assert case["reports"][0]["reason"] == "spam"


def test_decision_response_includes_reports(client, people, moderator):
    item = new_listing(client, people.add("Ece"))
    report(client, people.add("Veli"), "listing", item["id"], "spam", "Reklam.")
    case = queue(client, moderator)[0]

    response = decide(client, moderator, case["id"], "remove")

    assert response.status_code == 200, response.text
    assert [r["comment"] for r in response.json()["reports"]] == ["Reklam."]


def test_reports_are_loaded_with_one_query_per_page(client, people, moderator, session_factory):
    """N+1 yok: sayfadaki kayıt sayısı ne olursa olsun `reports` tablosu bir kez okunur."""
    organizer = people.add("Ece")
    reporters = [people.add(name) for name in ("Ali", "Veli", "Ayşe")]
    for index in range(3):
        item = new_listing(client, organizer, title=f"İlan {index}")
        for reporter in reporters:
            report(client, reporter, "listing", item["id"], "spam")

    statements: list[str] = []

    def count(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    engine = session_factory.kw["bind"]
    event.listen(engine, "before_cursor_execute", count)
    try:
        items = queue(client, moderator)
    finally:
        event.remove(engine, "before_cursor_execute", count)

    assert len(items) == 3 and all(len(item["reports"]) == 3 for item in items)
    assert sum("FROM reports" in statement for statement in statements) == 1


# ───────── askı içerik şikayetini kapatmaz (FR-49, FR-50; UC-19) ─────────


def test_suspending_the_author_leaves_the_listing_report_open(client, people, moderator, clock):
    """UC-19: içerik kararı (geri getir / kaldır) ayrı adımdır; yazarı askıya almak ilan
    şikayetini kapatmaz, yalnızca kullanıcı hakkındaki şikayetleri kapatır."""
    kaan = people.add("Kaan")
    item = new_listing(client, kaan)
    veli = people.add("Veli")
    report(client, veli, "listing", item["id"], "spam")
    kaan_id = user_id(client, kaan)
    report(client, veli, "user", kaan_id, "unsafe_behaviour")

    suspend(client, moderator, kaan_id, type="temporary", until=in_days(clock, 7))

    open_cases = queue(client, moderator)
    assert [(c["subject"]["type"], c["status"]) for c in open_cases] == [("listing", "open")]


# ───────── askıdaki kullanıcılar (US-31-S4, FR-50.3) ─────────


def test_lists_suspended_and_banned_users_newest_first(client, people, moderator, clock):
    kaan_id = user_id(client, people.add("Kaan"))
    mert_id = user_id(client, people.add("Mert"))
    user_id(client, people.add("Ali"))  # kısıtlanmamış: listede yok
    kaan_until = in_days(clock, 7)
    suspend(client, moderator, kaan_id, type="temporary", until=kaan_until, reason="Spam.")
    clock.advance(minutes=1)
    suspend(client, moderator, mert_id, type="permanent", reason="Tehdit.")

    page = suspended(client, moderator)

    assert page["totalItems"] == 2 and page["page"] == 1 and page["pageSize"] == 20
    mert, kaan = page["items"]
    assert mert["user"]["id"] == mert_id and mert["status"] == "banned"
    assert mert["until"] is None and mert["reason"] == "Tehdit."
    assert kaan["user"]["displayName"] == "Kaan" and kaan["status"] == "suspended"
    assert datetime.fromisoformat(kaan["until"]) == datetime.fromisoformat(kaan_until)
    assert kaan["reason"] == "Spam."
    assert kaan["decidedBy"]["displayName"] == "Moderatör"
    assert kaan["decidedAt"] < mert["decidedAt"]


def test_the_latest_decision_is_shown(client, people, moderator, clock):
    kaan_id = user_id(client, people.add("Kaan"))
    suspend(client, moderator, kaan_id, type="temporary", until=in_days(clock, 3), reason="İlk.")
    clock.advance(hours=1)
    suspend(client, moderator, kaan_id, type="permanent", reason="İkinci.")

    items = suspended(client, moderator)["items"]

    assert len(items) == 1
    assert items[0]["status"] == "banned" and items[0]["reason"] == "İkinci."
    assert items[0]["decidedAt"].startswith(clock.current.astimezone(ISTANBUL).isoformat()[:16])


def test_expired_and_reinstated_users_are_not_listed(client, people, moderator, clock):
    kaan_id = user_id(client, people.add("Kaan"))
    mert_id = user_id(client, people.add("Mert"))
    until = (clock.current + timedelta(hours=1)).astimezone(ISTANBUL).isoformat()
    suspend(client, moderator, kaan_id, type="temporary", until=until)
    suspend(client, moderator, mert_id, type="permanent")
    assert suspended(client, moderator)["totalItems"] == 2

    response = client.post(
        f"{API}/moderation/users/{mert_id}/reinstatement",
        json={"reason": "Hatalı yasaklama."},
        headers=moderator,
    )
    assert response.status_code == 204
    clock.advance(hours=1, seconds=1)  # askının süresi doldu

    assert suspended(client, moderator) == {
        "page": 1,
        "pageSize": 20,
        "totalItems": 0,
        "items": [],
    }


def test_suspensions_are_paginated(client, people, moderator, clock):
    ids = [user_id(client, people.add(f"Kisi{index}")) for index in range(3)]
    for target in ids:
        suspend(client, moderator, target, type="permanent")
        clock.advance(seconds=1)

    first = suspended(client, moderator, page=1, pageSize=2)
    second = suspended(client, moderator, page=2, pageSize=2)

    assert first["totalItems"] == 3
    assert [i["user"]["id"] for i in first["items"]] == [ids[2], ids[1]]
    assert [i["user"]["id"] for i in second["items"]] == [ids[0]]


def test_only_moderators_see_suspensions(client, people):
    assert_problem(client.get(SUSPENSIONS, headers=people.add("Ali")), 403, "FORBIDDEN")
    assert_problem(client.get(SUSPENSIONS), 401, "UNAUTHENTICATED")


def test_suspensions_orders_user_without_audit_row_last(
    client, people, moderator, clock, session_factory
):
    """İşlem kaydı olmayan askıdaki hesap NULLS LAST ile en sona düşer (SQLite = PostgreSQL)."""
    ali_id = user_id(client, people.add("Ali"))
    kaan_id = user_id(client, people.add("Kaan"))
    with session_factory() as db:
        ali = db.get(User, uuid.UUID(ali_id))
        ali.suspended_until = clock.current + timedelta(days=5)
        db.commit()
    suspend(client, moderator, kaan_id, type="temporary", until=in_days(clock, 7), reason="Spam.")

    statements: list[str] = []
    engine = session_factory.kw["bind"]

    def capture(_c, _cur, stmt, *_a):
        statements.append(stmt)

    event.listen(engine, "before_cursor_execute", capture)
    try:
        items = suspended(client, moderator)["items"]
    finally:
        event.remove(engine, "before_cursor_execute", capture)

    assert [item["user"]["id"] for item in items] == [kaan_id, ali_id]
    assert items[1]["decidedBy"] is None and items[1]["decidedAt"] is None
    assert any("NULLS LAST" in stmt.upper() for stmt in statements)
