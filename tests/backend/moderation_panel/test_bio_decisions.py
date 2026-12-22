"""Moderatörün bio kararı (#25; FR-45, FR-49, NFR-20): kuyruk önizlemesi, geri getirme ve
kaldırma. Bio'yu varsayılan anahtar kelime listesi işaretler."""

from .conftest import API, audit_actions, decide, queue

ME = f"{API}/users/me"
FLAGGED_BIO = "Salak olan yazmasın."
SAFE_BIO = "Hafta sonları bouldering."


def write_bio(client, headers, bio) -> dict:
    response = client.patch(ME, json={"bio": bio}, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def notices(client, headers) -> list[dict]:
    return client.get(f"{API}/notifications", headers=headers).json()["items"]


def notice(client, headers, type_) -> dict:
    # Testlerde saat durduğu için bildirimler aynı zamanı taşır; sıraya değil türe bakılır.
    [found] = [n for n in notices(client, headers) if n["type"] == type_]
    return found


def flagged_author(client, people, name="Ali") -> tuple[dict[str, str], str]:
    """Yeni bir kullanıcı ve incelemeye alınan bio'su: (başlık, kimlik)."""
    headers = people.add(name)
    assert write_bio(client, headers, FLAGGED_BIO)["bioStatus"] == "under_review"
    return headers, client.get(ME, headers=headers).json()["id"]


def public_bio(client, headers, user_id):
    response = client.get(f"{API}/users/{user_id}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["bio"]


def test_flagged_bio_is_queued_with_its_text_and_author(client, people, moderator):
    ali, ali_id = flagged_author(client, people)

    [item] = queue(client, moderator)

    assert item["kind"] == "flagged_content"
    assert item["subject"] == {"type": "bio", "id": ali_id, "preview": FLAGGED_BIO}
    assert item["concernedUser"]["displayName"] == "Ali"
    assert item["availableActions"] == ["restore", "remove", "suspend", "ban"]
    assert [n["type"] for n in notices(client, ali)] == ["content_under_review"]


def test_queue_shows_the_current_bio_after_an_edit(client, people, moderator):
    ali, _ = flagged_author(client, people)

    write_bio(client, ali, SAFE_BIO)

    [item] = queue(client, moderator)
    assert item["subject"]["preview"] == SAFE_BIO


def test_restore_shows_the_bio_again(client, people, moderator):
    ali, ali_id = flagged_author(client, people)
    viewer = people.add("Veli")
    assert public_bio(client, viewer, ali_id) is None
    [item] = queue(client, moderator)

    response = decide(client, moderator, item["id"], "restore", "Kural ihlali yok.")

    assert response.status_code == 200, response.text
    assert public_bio(client, viewer, ali_id) == FLAGGED_BIO
    assert client.get(ME, headers=ali).json()["bioStatus"] == "visible"
    assert notice(client, ali, "content_restored")["title"] == "Your bio is visible again"
    assert queue(client, moderator) == []


def test_remove_deletes_the_bio_and_tells_the_author_why(client, people, moderator):
    ali, ali_id = flagged_author(client, people)
    [item] = queue(client, moderator)

    response = decide(client, moderator, item["id"], "remove", "Hakaret içeriyor.")

    assert response.status_code == 200, response.text
    me = client.get(ME, headers=ali).json()
    assert (me["bio"], me["bioStatus"]) == (None, "removed")
    assert public_bio(client, people.add("Veli"), ali_id) is None
    removed = notice(client, ali, "content_removed")
    assert removed["title"] == "Your bio was removed"
    # FR-49.2: the author learns the reason.
    assert "Hakaret içeriyor." in removed["body"]


def test_bio_decisions_are_in_the_audit_log(client, people, moderator):
    _, ali_id = flagged_author(client, people)
    decide(client, moderator, queue(client, moderator)[0]["id"], "restore", "Kural ihlali yok.")
    _, veli_id = flagged_author(client, people, "Veli")
    decide(client, moderator, queue(client, moderator)[0]["id"], "remove", "Hakaret içeriyor.")

    response = client.get(f"{API}/moderation/audit-log", headers=moderator)

    entries = {
        (e["action"], e["targetType"], e["targetId"], e["reason"]) for e in response.json()["items"]
    }
    assert entries == {
        ("restore", "bio", ali_id, "Kural ihlali yok."),
        ("remove", "bio", veli_id, "Hakaret içeriyor."),
    }
    assert sorted(audit_actions(client, moderator)) == ["remove", "restore"]


def test_author_can_write_a_new_bio_after_removal(client, people, moderator):
    ali, ali_id = flagged_author(client, people)
    decide(client, moderator, queue(client, moderator)[0]["id"], "remove", "Hakaret içeriyor.")

    # The new bio goes through the same check: a clean one is shown at once...
    assert write_bio(client, ali, SAFE_BIO)["bioStatus"] == "visible"
    assert public_bio(client, people.add("Veli"), ali_id) == SAFE_BIO
    # ...and a flagged one goes to the queue again.
    assert write_bio(client, ali, FLAGGED_BIO)["bioStatus"] == "under_review"
    assert [item["subject"]["id"] for item in queue(client, moderator)] == [ali_id]


def test_flagged_bio_after_removal_notifies_the_author_again(client, people, moderator):
    """FR-45.1: önceki durum under_review değilse ve yeni durum under_review ise bildirim gider;
    removed'dan incelemeye geçiş de buna dahil."""
    ali, _ = flagged_author(client, people)
    decide(client, moderator, queue(client, moderator)[0]["id"], "remove", "Hakaret içeriyor.")
    assert client.get(ME, headers=ali).json()["bioStatus"] == "removed"

    assert write_bio(client, ali, f"{FLAGGED_BIO} Yine.")["bioStatus"] == "under_review"

    types = [n["type"] for n in notices(client, ali)]
    assert sorted(types) == ["content_removed", "content_under_review", "content_under_review"]
