"""US-06 (FR-06) ile bildirimler (#42): silinen organizatörün ilanlarındaki katılımcılara iptal
bildirimi gider (US-06-S2); silinen hesabın bildirimleri, push tercihleri ve cihaz token'ları
silinir, cihazına push gitmez (FR-06.1)."""

from sqlalchemy import func, select

from app.models.notification import DisabledPushType, Notification, PushToken

from ..auth.conftest import PASSWORD
from .conftest import API, LISTINGS, deliver, joined, new_listing, register_device, types

ME = f"{API}/users/me"


def delete_account(client, headers):
    response = client.request("DELETE", ME, json={"password": PASSWORD}, headers=headers)
    assert response.status_code == 204, response.text


def count(session_factory, model) -> int:
    with session_factory() as db:
        return db.scalar(select(func.count()).select_from(model))


def test_us06_s2_participants_are_notified_when_the_organizer_deletes_the_account(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, joinMode="open")
    joined(client, people.add("Ali"), item["id"])

    delete_account(client, organizer)

    assert "listing_cancelled" in types(client, people.h("Ali"))
    assert client.get(f"{LISTINGS}/{item['id']}").json()["status"] == "cancelled"


def test_us06_s1_notifications_and_devices_are_deleted(client, people, session_factory, push):
    ali = people.add("Ali")
    register_device(client, ali)
    response = client.put(
        f"{ME}/notification-preferences",
        json={"push": [{"type": "new_message", "enabled": False}]},
        headers=ali,
    )
    assert response.status_code == 200, response.text
    item = new_listing(client, ali, joinMode="approval_required")
    joined(client, people.add("Ece"), item["id"])  # Ali'ye bildirim, push henüz gönderilmedi
    assert types(client, ali) == ["join_request_received"]

    delete_account(client, ali)

    assert count(session_factory, PushToken) == 0
    assert count(session_factory, DisabledPushType) == 0
    with session_factory() as db:
        assert "join_request_received" not in db.scalars(select(Notification.type)).all()
    # Bekleyen push silinen hesabın cihazına gitmez.
    deliver(session_factory, push)
    assert all("ExponentPushToken[abc]" not in m.tokens for m in push.sent)
