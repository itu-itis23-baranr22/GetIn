"""US-22-S2, S4 ve US-38 (FR-28) kabul testleri: push bildirimleri, tercihler ve yeniden deneme
(tests/features/t09_participation_notifications.feature).

Gerçek Expo gönderimi Hakan'ın payıdır (services/push.py); burada sahte gönderici kullanılır.
"""

from sqlalchemy import text

from app.services import jobs

from .conftest import (
    API,
    act,
    deliver,
    joined,
    new_listing,
    notifications,
    register_device,
)

PREFS = f"{API}/users/me/notification-preferences"
APPROVAL_PUSH = text(
    "SELECT push_status, push_attempts FROM notifications WHERE type = 'join_request_approved'"
)


def approved_request(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer)
    ali = people.add("Ali")
    register_device(client, ali)
    request = joined(client, ali, item["id"])
    act(client, organizer, request["id"], "approve")
    return ali, request


def test_us22_s2_push_on_approval(client, people, session_factory, push):
    ali, request = approved_request(client, people)

    assert deliver(session_factory, push) == 1

    message = push.sent[0]
    assert message.tokens == ["ExponentPushToken[abc]"]
    assert message.title == "İsteğin onaylandı"
    assert message.data["type"] == "join_request_approved"
    assert message.data["joinRequestId"] == request["id"]
    assert deliver(session_factory, push) == 0  # ikinci kez gönderilmez


def test_users_without_a_device_get_no_push(client, people, session_factory, push):
    organizer = people.add("Ece")
    joined(client, people.add("Ali"), new_listing(client, organizer)["id"])

    assert deliver(session_factory, push) == 0
    assert push.sent == []
    assert notifications(client, organizer)["unreadCount"] == 1


def test_us38_s1_turned_off_type_sends_no_push_but_keeps_the_notification(
    client, people, session_factory, push
):
    organizer = people.add("Ece")
    item = new_listing(client, organizer)
    ali = people.add("Ali")
    register_device(client, ali)
    client.put(
        PREFS, json={"push": [{"type": "join_request_approved", "enabled": False}]}, headers=ali
    )
    request = joined(client, ali, item["id"])
    act(client, organizer, request["id"], "approve")

    deliver(session_factory, push)

    assert push.sent == []
    assert notifications(client, ali)["items"][0]["type"] == "join_request_approved"


def test_us38_s2_other_types_are_unaffected(client, people, session_factory, push):
    ali = people.add("Ali")
    client.put(PREFS, json={"push": [{"type": "new_message", "enabled": False}]}, headers=ali)
    organizer = people.add("Ece")
    item = new_listing(client, organizer)
    register_device(client, ali)
    request = joined(client, ali, item["id"])
    act(client, organizer, request["id"], "approve")

    assert deliver(session_factory, push) == 1


def test_preferences_default_to_enabled_and_can_be_replaced(client, people):
    ali = people.add("Ali")

    prefs = client.get(PREFS, headers=ali).json()["push"]
    assert all(p["enabled"] for p in prefs)
    assert {p["type"] for p in prefs} >= {"new_message", "join_request_approved"}

    saved = client.put(
        PREFS, json={"push": [{"type": "new_message", "enabled": False}]}, headers=ali
    ).json()["push"]
    assert [p["type"] for p in saved if not p["enabled"]] == ["new_message"]
    # PUT tercihlerin tamamını değiştirir: listede olmayan tür tekrar açılır.
    saved = client.put(PREFS, json={"push": []}, headers=ali).json()["push"]
    assert all(p["enabled"] for p in saved)


def test_unknown_preference_type(client, people):
    response = client.put(
        PREFS, json={"push": [{"type": "nonsense", "enabled": False}]}, headers=people.add("Ali")
    )

    assert response.status_code == 422


def test_us22_s4_push_failure_keeps_the_notification_and_retries(
    client, people, session_factory, push, clock
):
    ali, _ = approved_request(client, people)
    push.fail = True

    assert deliver(session_factory, push) == 0
    assert notifications(client, ali)["items"][0]["type"] == "join_request_approved"
    with session_factory() as db:
        row = db.execute(APPROVAL_PUSH).one()
    assert tuple(row) == ("pending", 1)

    push.fail = False
    assert deliver(session_factory, push) == 0  # yeniden deneme zamanı gelmedi
    clock.advance(minutes=1)
    assert deliver(session_factory, push) == 1


def test_push_gives_up_after_five_attempts(client, people, session_factory, push, clock):
    approved_request(client, people)
    push.fail = True
    for _ in range(5):
        deliver(session_factory, push)
        clock.advance(minutes=20)

    with session_factory() as db:
        row = db.execute(APPROVAL_PUSH).one()
    assert tuple(row) == ("failed", 5)


def test_push_tokens_are_idempotent_and_move_between_accounts(client, people):
    ali, veli = people.add("Ali"), people.add("Veli")
    register_device(client, ali)
    register_device(client, ali)  # aynı token tekrar
    register_device(client, veli)  # aynı telefonda başka hesap

    response = client.delete(f"{API}/users/me/push-tokens/ExponentPushToken[abc]", headers=veli)

    assert response.status_code == 204
    assert (
        client.post(
            f"{API}/users/me/push-tokens", json={"token": "x", "platform": "web"}, headers=ali
        ).status_code
        == 422
    )


def test_background_job_runs_everything(client, people, session_factory, push, monkeypatch):
    """jobs.run_once: zaman aşımları, hatırlatmalar ve push tek turda işlenir."""
    approved_request(client, people)
    monkeypatch.setattr(jobs, "SessionLocal", session_factory)

    jobs.run_once(push)

    assert [m.title for m in push.sent] == ["İsteğin onaylandı"]
