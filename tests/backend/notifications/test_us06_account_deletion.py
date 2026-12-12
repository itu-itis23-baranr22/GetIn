"""US-06 (FR-06) ile bildirimler (#42): silinen organizatörün ilanlarındaki katılımcılara iptal
bildirimi gider (US-06-S2); silinen hesabın bildirimleri, push tercihleri ve cihaz token'ları
silinir, cihazına push gitmez; adı başkalarının bildirimlerinde de kalmaz (FR-06.1)."""

from sqlalchemy import func, select

from app.models.notification import DisabledPushType, Notification, PushToken

from ..auth.conftest import PASSWORD
from .conftest import (
    API,
    LISTINGS,
    act,
    deliver,
    joined,
    new_listing,
    notifications,
    register_device,
    types,
)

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


def bodies(client, headers) -> str:
    return " | ".join(n["body"] for n in notifications(client, headers)["items"])


def test_fr06_the_name_disappears_from_the_notifications_of_others(
    client, people, session_factory, push
):
    ece, ali = people.add("Ece"), people.add("Ali")
    item = new_listing(client, ece, title="Yürüyüş", joinMode="open")
    request = joined(client, ali, item["id"])
    response = client.post(
        f"{LISTINGS}/{item['id']}/messages", json={"body": "Merhaba"}, headers=ali
    )
    assert response.status_code == 201, response.text
    assert act(client, ali, request["id"], "withdraw").status_code == 200
    texts = [
        '"Yürüyüş" etkinliğine katıldı.',
        '"Yürüyüş" panosuna yazdı.',
        '"Yürüyüş" etkinliğinden ayrıldı.',
    ]
    assert all(f"Ali {text}" in bodies(client, ece) for text in texts)
    register_device(client, ece)

    delete_account(client, ali)

    after = bodies(client, ece)
    assert "Ali" not in after
    assert all(f"Deleted user {text}" in after for text in texts)
    with session_factory() as db:
        assert not any("Ali" in body for body in db.scalars(select(Notification.body)))
    # Silmeden önce yazılmış ama gönderilmemiş push'ta da ad yoktur.
    deliver(session_factory, push)
    assert len(push.sent) == 3
    assert not any("Ali" in m.body for m in push.sent)
