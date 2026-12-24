"""Üst üste 3'ten fazla işaretlenen pano mesajı kuralı: 4. ve sonraki işaretli mesajlar
moderatör kuyruğuna düşmeden reddedilir ve onaylı katılımcı çıkarılır (organizatör hariç).
"""

from datetime import timedelta

from sqlalchemy import text

from .conftest import API, assert_problem, board, joined, new_listing, post, posted, read

FLAGGED = "Salak gibi davranmayın."
QUEUE = f"{API}/moderation/queue"


def _make_moderator(people, session_factory) -> dict[str, str]:
    headers = people.add("Moderatör")
    with session_factory() as db:
        db.execute(
            text("UPDATE users SET role = 'moderator' WHERE email = :e"),
            {"e": people.emails["Moderatör"]},
        )
        db.commit()
    return headers


def _open_flagged_cases(client, moderator) -> list[dict]:
    response = client.get(QUEUE, params={"kind": "flagged_content"}, headers=moderator)
    assert response.status_code == 200, response.text
    return response.json()["items"]


def test_fourth_consecutive_flagged_message_rejects_removes_participant_and_promotes_waitlist(
    client, people, session_factory, clock
):
    moderator = _make_moderator(people, session_factory)
    organizer = people.add("Ece")
    # Kapasite 2: organizatör + 1 onaylı (Ali); Can bekleme listesine girer.
    item = new_listing(client, organizer, joinMode="open", capacity=2)
    ali = people.add("Ali")
    can = people.add("Can")
    joined(client, ali, item["id"])
    joined(client, can, item["id"])

    for n in range(3):
        msg = posted(client, ali, item["id"], f"{FLAGGED} #{n + 1}")
        assert msg["moderationStatus"] == "under_review"
        clock.advance(seconds=1)

    assert len(_open_flagged_cases(client, moderator)) == 3

    # 4. üst üste işaretlenen mesaj: moderatöre düşmez, kaydedilmez, Ali çıkarılır.
    fourth = post(client, ali, item["id"], f"{FLAGGED} #4")
    assert_problem(fourth, 403, "REMOVED_FOR_FLAGGED_MESSAGES")

    assert len(_open_flagged_cases(client, moderator)) == 3
    assert len(read(client, organizer, item["id"])["items"]) == 3
    assert_problem(client.get(board(item["id"]), headers=ali), 403, "BOARD_ACCESS_DENIED")

    # Katılım isteği `removed` olmuş; yeniden başvuru reddedilir, moderasyon gerekçesi döner.
    ali_requests = client.get(f"{API}/users/me/join-requests", headers=ali).json()["items"]
    assert ali_requests[0]["status"] == "removed"
    assert ali_requests[0]["removalReason"] == (
        "Removed automatically after repeated flagged messages."
    )
    ali_detail = client.get(f"{API}/listings/{item['id']}", headers=ali).json()
    assert ali_detail["viewer"]["joinRequestStatus"] == "removed"
    assert ali_detail["viewer"]["removalReason"] == (
        "Removed automatically after repeated flagged messages."
    )
    rejoin = client.post(f"{API}/listings/{item['id']}/join-requests", json={}, headers=ali)
    assert_problem(rejoin, 409, "PREVIOUSLY_REJECTED")

    # Ali'ye çıkarılma bildirimi gider; boşalan yer Can'a teklif edilir.
    ali_notes = client.get(f"{API}/notifications", headers=ali).json()["items"]
    assert ali_notes[0]["type"] == "participant_removed"
    assert "repeated flagged messages" in ali_notes[0]["body"]
    can_requests = client.get(f"{API}/users/me/join-requests", headers=can).json()["items"]
    assert can_requests[0]["status"] == "offered"


def test_organizer_manual_removal_leaves_viewer_removal_reason_empty(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, joinMode="open", capacity=3)
    ali = people.add("Ali")
    req = joined(client, ali, item["id"])

    removed = client.post(
        f"{API}/join-requests/{req['id']}/remove",
        json={"reason": "No equipment"},
        headers=organizer,
    )
    assert removed.status_code == 200, removed.text
    detail = client.get(f"{API}/listings/{item['id']}", headers=ali).json()
    assert detail["viewer"]["joinRequestStatus"] == "removed"
    assert detail["viewer"]["removalReason"] is None
    requests = client.get(f"{API}/users/me/join-requests", headers=ali).json()["items"]
    assert requests[0]["status"] == "removed"
    assert requests[0]["removalReason"] is None


def test_streak_counts_across_different_listings(client, people, session_factory, clock):
    moderator = _make_moderator(people, session_factory)
    ece = people.add("Ece")
    listing_a = new_listing(client, ece, joinMode="open")
    listing_b = new_listing(client, ece, joinMode="open")
    ali = people.add("Ali")
    joined(client, ali, listing_a["id"])
    joined(client, ali, listing_b["id"])

    # 2 işaretli mesaj A ilanında, 1 işaretli mesaj B ilanında = üst üste 3.
    posted(client, ali, listing_a["id"], f"{FLAGGED} A1")
    clock.advance(seconds=1)
    posted(client, ali, listing_a["id"], f"{FLAGGED} A2")
    clock.advance(seconds=1)
    posted(client, ali, listing_b["id"], f"{FLAGGED} B1")
    clock.advance(seconds=1)

    assert len(_open_flagged_cases(client, moderator)) == 3

    # 4. işaretli mesaj B ilanında: reddedilir ve Ali B'den çıkarılır.
    fourth = post(client, ali, listing_b["id"], f"{FLAGGED} B2")
    assert_problem(fourth, 403, "REMOVED_FOR_FLAGGED_MESSAGES")
    assert len(_open_flagged_cases(client, moderator)) == 3
    assert_problem(client.get(board(listing_b["id"]), headers=ali), 403, "BOARD_ACCESS_DENIED")


def test_deleting_flagged_message_does_not_reset_streak(client, people, session_factory, clock):
    moderator = _make_moderator(people, session_factory)
    ece = people.add("Ece")
    item = new_listing(client, ece, joinMode="open")
    ali = people.add("Ali")
    joined(client, ali, item["id"])

    for n in range(3):
        msg = posted(client, ali, item["id"], f"{FLAGGED} #{n + 1}")
        assert client.delete(f"{board(item['id'])}/{msg['id']}", headers=ali).status_code == 204
        clock.advance(seconds=1)

    fourth = post(client, ali, item["id"], f"{FLAGGED} #4")
    assert_problem(fourth, 403, "REMOVED_FOR_FLAGGED_MESSAGES")
    assert len(_open_flagged_cases(client, moderator)) == 3


def test_clean_message_breaks_the_streak(client, people, session_factory, clock):
    moderator = _make_moderator(people, session_factory)
    ece = people.add("Ece")
    item = new_listing(client, ece, joinMode="open")
    ali = people.add("Ali")
    joined(client, ali, item["id"])

    posted(client, ali, item["id"], f"{FLAGGED} #1")
    clock.advance(seconds=1)
    posted(client, ali, item["id"], f"{FLAGGED} #2")
    clock.advance(seconds=1)
    clean = posted(client, ali, item["id"], "Saat dokuzda buluşuyoruz.")
    assert clean["moderationStatus"] == "visible"
    clock.advance(seconds=1)

    # Seri sıfırlandı: yeni 2 işaretli mesaj kabul edilir (under_review), çıkarılmaz.
    third = posted(client, ali, item["id"], f"{FLAGGED} #3")
    clock.advance(seconds=1)
    fourth = posted(client, ali, item["id"], f"{FLAGGED} #4")
    assert third["moderationStatus"] == "under_review"
    assert fourth["moderationStatus"] == "under_review"
    assert len(_open_flagged_cases(client, moderator)) == 4


def test_moderator_restore_breaks_the_streak(client, people, session_factory, clock):
    moderator = _make_moderator(people, session_factory)
    ece = people.add("Ece")
    item = new_listing(client, ece, joinMode="open")
    ali = people.add("Ali")
    joined(client, ali, item["id"])

    for n in range(3):
        posted(client, ali, item["id"], f"{FLAGGED} #{n + 1}")
        clock.advance(seconds=1)

    cases = _open_flagged_cases(client, moderator)
    assert len(cases) == 3
    decision = client.post(
        f"{API}/moderation/cases/{cases[1]['id']}/decision",
        json={"action": "restore", "reason": "False positive."},
        headers=moderator,
    )
    assert decision.status_code == 200, decision.text
    clock.advance(seconds=1)

    # Biri `visible` olduğu için son 3 mesajın tamamı işaretli değil; yeni mesaj under_review olur.
    next_msg = posted(client, ali, item["id"], f"{FLAGGED} #4")
    assert next_msg["moderationStatus"] == "under_review"


def test_organizer_message_is_rejected_without_removing_organizer(
    client, people, session_factory, clock
):
    moderator = _make_moderator(people, session_factory)
    organizer = people.add("Ece")
    item = new_listing(client, organizer, joinMode="open")

    for n in range(3):
        msg = posted(client, organizer, item["id"], f"{FLAGGED} #{n + 1}")
        assert msg["moderationStatus"] == "under_review"
        clock.advance(seconds=1)

    fourth = post(client, organizer, item["id"], f"{FLAGGED} #4")
    assert_problem(fourth, 403, "MESSAGE_REJECTED")
    assert len(_open_flagged_cases(client, moderator)) == 3
    assert len(read(client, organizer, item["id"])["items"]) == 3

    # Organizatör panoya erişmeye ve temiz mesaj yazmaya devam edebilir.
    clean = posted(client, organizer, item["id"], "Herkes zamanında gelsin.")
    assert clean["moderationStatus"] == "visible"


def test_started_activity_still_rejects_and_removes_without_waitlist_offer(
    client, people, session_factory, clock
):
    moderator = _make_moderator(people, session_factory)
    ece = people.add("Ece")
    soon = (clock.now() + timedelta(hours=1)).isoformat()
    item = new_listing(client, ece, joinMode="open", capacity=2, startTime=soon)
    ali = people.add("Ali")
    can = people.add("Can")
    joined(client, ali, item["id"])
    joined(client, can, item["id"])

    # Etkinlik başlasın (JWT 24 saat geçerli olduğu için 2 saat ilerletmek yeterli).
    clock.advance(hours=2)

    for n in range(3):
        posted(client, ali, item["id"], f"{FLAGGED} #{n + 1}")
        clock.advance(seconds=1)

    fourth = post(client, ali, item["id"], f"{FLAGGED} #4")
    assert_problem(fourth, 403, "REMOVED_FOR_FLAGGED_MESSAGES")
    assert len(_open_flagged_cases(client, moderator)) == 3
    assert_problem(client.get(board(item["id"]), headers=ali), 403, "BOARD_ACCESS_DENIED")

    # Etkinlik başladığı için bekleme listesine teklif yapılmaz (expired).
    can_requests = client.get(
        f"{API}/users/me/join-requests", params={"upcomingOnly": "false"}, headers=can
    ).json()["items"]
    assert can_requests[0]["status"] == "expired"
