"""US-23 (FR-30, FR-31) ve US-37 (FR-32) kabul testleri: mesaj panosu
(tests/features/t10_message_board.feature).

US-23-S1'deki "10 saniye içinde" istemcinin yoklama aralığıdır (WBS-10.2); sunucu tarafında
`after` ile yoklamanın yeni mesajları kaçırmadan döndürmesi test edilir.
"""

from ..auth.conftest import PASSWORD
from .conftest import (
    API,
    act,
    assert_problem,
    board,
    bodies,
    joined,
    new_listing,
    post,
    posted,
    read,
)


def board_with_member(client, people):
    """Ece organizatör, Ali onaylı katılımcı."""
    organizer = people.add("Ece")
    item = new_listing(client, organizer, joinMode="open")
    ali = people.add("Ali")
    joined(client, ali, item["id"])
    return organizer, ali, item


def test_us23_s1_post_a_message(client, people):
    organizer, ali, item = board_with_member(client, people)

    message = posted(client, ali, item["id"], "  Otoparkta 8:45'te buluşalım mı?  ")

    assert message["body"] == "Otoparkta 8:45'te buluşalım mı?"
    assert message["author"]["displayName"] == "Ali"
    assert message["moderationStatus"] == "visible"
    assert bodies(read(client, organizer, item["id"])) == ["Otoparkta 8:45'te buluşalım mı?"]


def test_us23_s1_polling_returns_only_new_messages_in_order(client, people):
    organizer, ali, item = board_with_member(client, people)
    first = posted(client, ali, item["id"], "Bir")
    posted(client, organizer, item["id"], "İki")
    posted(client, ali, item["id"], "Üç")

    page = read(client, organizer, item["id"], after=first["id"])

    assert bodies(page) == ["İki", "Üç"]
    assert page["nextCursor"] is None
    last = page["items"][-1]["id"]
    assert read(client, organizer, item["id"], after=last)["items"] == []


def test_paging_with_limit(client, people):
    organizer, ali, item = board_with_member(client, people)
    for n in range(5):
        posted(client, ali, item["id"], f"Mesaj {n}")

    page = read(client, organizer, item["id"], limit=2)
    assert bodies(page) == ["Mesaj 0", "Mesaj 1"]
    page = read(client, organizer, item["id"], limit=2, after=page["nextCursor"])
    assert bodies(page) == ["Mesaj 2", "Mesaj 3"]
    page = read(client, organizer, item["id"], limit=2, after=page["nextCursor"])
    assert bodies(page) == ["Mesaj 4"] and page["nextCursor"] is None


def test_us23_s2_not_approved(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer)
    ali = people.add("Ali")
    joined(client, ali, item["id"])  # bekliyor
    stranger = people.add("Veli")

    for headers in (ali, stranger):
        assert_problem(client.get(board(item["id"]), headers=headers), 403, "BOARD_ACCESS_DENIED")
        assert_problem(post(client, headers, item["id"], "Merhaba"), 403, "BOARD_ACCESS_DENIED")


def test_access_ends_when_leaving_or_removed(client, people):
    organizer, ali, item = board_with_member(client, people)
    request = client.get(f"{API}/users/me/join-requests", headers=ali).json()["items"][0]

    act(client, organizer, request["id"], "remove")

    assert_problem(client.get(board(item["id"]), headers=ali), 403, "BOARD_ACCESS_DENIED")


def test_sign_in_required_and_unknown_listing(client, people):
    assert_problem(
        client.get(board("00000000-0000-4000-8000-000000000000")), 401, "UNAUTHENTICATED"
    )
    response = client.get(board("00000000-0000-4000-8000-000000000000"), headers=people.add("Ali"))
    assert_problem(response, 404, "NOT_FOUND")


def test_message_length(client, people):
    _, ali, item = board_with_member(client, people)

    assert_problem(post(client, ali, item["id"], "   "), 422, "VALIDATION_FAILED")
    assert_problem(post(client, ali, item["id"], "x" * 1001), 422, "VALIDATION_FAILED")
    assert posted(client, ali, item["id"], "x" * 1000)["body"] == "x" * 1000


def test_new_message_notifies_the_other_members_once(client, people):
    organizer, ali, item = board_with_member(client, people)

    posted(client, ali, item["id"], "Bir")
    posted(client, ali, item["id"], "İki")  # okunmamış bildirim varken yenisi eklenmez

    notes = client.get(f"{API}/notifications", headers=organizer).json()["items"]
    assert [n["type"] for n in notes].count("new_message") == 1
    assert all(
        n["type"] != "new_message"
        for n in client.get(f"{API}/notifications", headers=ali).json()["items"]
    )


def test_flagged_message_is_hidden_from_others(client, people):
    """FR-44, FR-45 (US-28-S1): işaretlenen mesajı yalnızca yazarı görür."""
    organizer, ali, item = board_with_member(client, people)

    message = posted(client, ali, item["id"], "Salak gibi davranmayın.")

    assert message["moderationStatus"] == "under_review"
    assert message["body"] == "Salak gibi davranmayın."  # yazar görür
    seen = read(client, organizer, item["id"])["items"][0]
    assert seen["moderationStatus"] == "under_review" and seen["body"] is None
    notes = client.get(f"{API}/notifications", headers=ali).json()["items"]
    assert notes[0]["type"] == "content_under_review"
    assert all(
        n["type"] != "new_message"
        for n in client.get(f"{API}/notifications", headers=organizer).json()["items"]
    )


def test_us37_s1_delete_my_own_message(client, people):
    organizer, ali, item = board_with_member(client, people)
    message = posted(client, ali, item["id"], "Yanlış yazdım")

    response = client.delete(f"{board(item['id'])}/{message['id']}", headers=ali)

    assert response.status_code == 204
    assert read(client, organizer, item["id"])["items"] == []
    assert read(client, ali, item["id"])["items"] == []


def test_us37_s2_organizer_deletes_a_message(client, people):
    organizer, ali, item = board_with_member(client, people)
    message = posted(client, ali, item["id"], "Reklam")

    assert (
        client.delete(f"{board(item['id'])}/{message['id']}", headers=organizer).status_code == 204
    )
    assert read(client, ali, item["id"])["items"] == []


def test_us37_s3_other_participants_messages(client, people):
    organizer, ali, item = board_with_member(client, people)
    veli = people.add("Veli")
    joined(client, veli, item["id"])
    message = posted(client, ali, item["id"], "Benim mesajım")

    response = client.delete(f"{board(item['id'])}/{message['id']}", headers=veli)

    assert_problem(response, 403, "FORBIDDEN")
    assert bodies(read(client, organizer, item["id"])) == ["Benim mesajım"]


def test_delete_twice_or_unknown(client, people):
    _, ali, item = board_with_member(client, people)
    message = posted(client, ali, item["id"], "Bir kez")
    client.delete(f"{board(item['id'])}/{message['id']}", headers=ali)

    response = client.delete(f"{board(item['id'])}/{message['id']}", headers=ali)

    assert_problem(response, 404, "NOT_FOUND")


def test_unknown_cursor(client, people):
    organizer, _, item = board_with_member(client, people)

    response = client.get(
        board(item["id"]),
        params={"after": "00000000-0000-4000-8000-000000000000"},
        headers=organizer,
    )

    assert_problem(response, 422, "VALIDATION_FAILED")


def test_fr06_messages_of_a_deleted_user_stay_without_author(client, people):
    organizer, ali, item = board_with_member(client, people)
    posted(client, ali, item["id"], "Görüşürüz")
    response = client.request("DELETE", f"{API}/users/me", json={"password": PASSWORD}, headers=ali)
    assert response.status_code == 204, response.text

    message = read(client, organizer, item["id"])["items"][0]

    assert message["author"] is None
    assert message["body"] == "Görüşürüz"


def test_changes_are_polled_with_changed_since(client, people, clock):
    """Silinen mesajı zaten almış istemci, `changedSince` ile bunu öğrenir (FR-31, FR-32)."""
    organizer, ali, item = board_with_member(client, people)
    first = posted(client, ali, item["id"], "Bir")
    posted(client, ali, item["id"], "İki")
    clock.advance(seconds=1)
    synced = read(client, organizer, item["id"])["syncedAt"]
    assert read(client, organizer, item["id"], changedSince=synced)["items"] == []

    clock.advance(seconds=1)
    client.delete(f"{board(item['id'])}/{first['id']}", headers=ali)

    changes = read(client, organizer, item["id"], changedSince=synced)
    assert [(m["id"], m["deleted"], m["body"]) for m in changes["items"]] == [
        (first["id"], True, None)
    ]
    # Normal liste silinen mesajı göstermez.
    assert bodies(read(client, organizer, item["id"])) == ["İki"]


def test_moderation_runs_before_the_listing_lock(client, people, monkeypatch):
    """Yavaş yapay zekâ çağrısı ilan kilidini tutmasın: önce sınıflandırma, sonra kilit ve kayıt."""
    from app.moderation import ModerationService
    from app.services import participation_service

    _, ali, item = board_with_member(client, people)
    order = []
    original_classify = ModerationService.classify
    original_record = ModerationService.record
    original_lock = participation_service.lock_listing

    def classify(self, ref):
        order.append("classify")
        return original_classify(self, ref)

    def record(self, ref, decision):
        order.append("record")
        return original_record(self, ref, decision)

    def lock(db, listing_id):
        order.append("lock")
        return original_lock(db, listing_id)

    monkeypatch.setattr(ModerationService, "classify", classify)
    monkeypatch.setattr(ModerationService, "record", record)
    monkeypatch.setattr(participation_service, "lock_listing", lock)

    posted(client, ali, item["id"], "Merhaba")

    assert order == ["classify", "lock", "record"]
