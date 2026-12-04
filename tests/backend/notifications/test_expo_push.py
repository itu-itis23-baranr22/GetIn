import json
from http.client import RemoteDisconnected
from unittest.mock import Mock

import pytest
from app.core.config import get_settings
from app.models.notification import PushDelivery, PushToken
from app.services import push
from sqlalchemy import select

from .conftest import (
    API,
    act,
    deliver,
    joined,
    new_listing,
    notifications,
    register_device,
)
from .test_us38_push import APPROVAL_PUSH

FIRST = "ExpoPushToken[fake-first]"
SECOND = "ExponentPushToken[fake-second]"
FAKE_ACCESS_TOKEN = "fake-test-access-token"


def ticket(ticket_id):
    return {"status": "ok", "id": ticket_id}


def rejection(code):
    return {
        "status": "error",
        "details": {"error": code},
        "message": f"Rejected: {SECOND}",
    }


@pytest.fixture
def http(monkeypatch):
    connection = Mock()
    factory = Mock(return_value=connection)
    monkeypatch.setattr(push, "HTTPSConnection", factory, raising=False)
    return factory, connection


def response(payload, status=200):
    body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    return Mock(status=status, read=Mock(return_value=body))


def send(*tokens):
    return push.ExpoPushSender(timeout=2.5, access_token=FAKE_ACCESS_TOKEN).send(
        push.PushMessage(
            list(tokens), "İsteğin onaylandı", "Etkinlik: yürüyüş", {"listingId": "42"}
        )
    )


def test_sends_json_and_matches_tickets_to_devices(http):
    factory, connection = http
    connection.getresponse.return_value = response(
        {"data": [ticket("one"), ticket("two")]}
    )

    results = send(FIRST, SECOND)

    factory.assert_called_once_with("exp.host", timeout=2.5)
    args, kwargs = connection.request.call_args
    assert args == ("POST", "/--/api/v2/push/send")
    assert kwargs["headers"]["Content-Type"] == "application/json"
    assert kwargs["headers"]["Accept"] == "application/json"
    assert kwargs["headers"]["Authorization"] == f"Bearer {FAKE_ACCESS_TOKEN}"
    assert json.loads(kwargs["body"]) == [
        {
            "to": token,
            "title": "GetIn",
            "body": "You have a new notification.",
            "data": {"screen": "notifications"},
        }
        for token in (FIRST, SECOND)
    ]
    assert [(r.token, r.ticket_id) for r in results] == [
        (FIRST, "one"),
        (SECOND, "two"),
    ]
    connection.close.assert_called_once()


def test_mixed_tickets_keep_the_accepted_device_and_classify_errors(http, caplog):
    _, connection = http
    connection.getresponse.return_value = response(
        {
            "data": [
                ticket("one"),
                rejection("DeviceNotRegistered"),
                rejection("MessageRateExceeded"),
                rejection("MessageTooBig"),
            ]
        }
    )

    results = send(FIRST, SECOND, "fake-third", "fake-fourth")

    assert [(r.token, r.ticket_id, r.error, r.retryable) for r in results] == [
        (FIRST, "one", None, False),
        (SECOND, None, "DeviceNotRegistered", False),
        ("fake-third", None, "MessageRateExceeded", True),
        ("fake-fourth", None, "MessageTooBig", False),
    ]
    assert SECOND not in repr(results)
    assert all(value not in caplog.text for value in (FIRST, SECOND, FAKE_ACCESS_TOKEN))


@pytest.mark.parametrize("status", [408, 429, 500, 503, 400, 401, 403])
def test_http_status_classification(http, status):
    _, connection = http
    reply = response({"errors": [{"message": SECOND}]}, status)
    connection.getresponse.return_value = reply

    (result,) = send(FIRST)

    assert result.ticket_id is None
    assert result.retryable == (status in {408, 429, 500, 503})
    reply.read.assert_not_called()
    connection.close.assert_called_once()


@pytest.mark.parametrize(
    "error", [TimeoutError("fake token"), RemoteDisconnected("fake token")]
)
def test_network_errors_are_retryable_and_close_the_connection(http, error):
    _, connection = http
    connection.getresponse.side_effect = error

    (result,) = send(FIRST)

    assert result.error == "unavailable"
    assert result.retryable
    connection.close.assert_called_once()


@pytest.mark.parametrize(
    "payload",
    [
        b"not json",
        ["not an envelope"],
        {"data": []},
        {"data": [ticket("first"), ticket("extra")]},
        {"data": [{"status": "ok"}]},
        {"data": [{"status": "ok", "id": " "}]},
        {"data": [ticket("inconsistent")], "errors": [{"code": "UNAUTHORIZED"}]},
    ],
)
def test_invalid_response_is_retryable(http, payload):
    _, connection = http
    connection.getresponse.return_value = response(payload)

    (result,) = send(FIRST)

    assert result.ticket_id is None
    assert result.error == "invalid_response"
    assert result.retryable


def test_bad_ticket_preserves_other_tickets_if_positions_are_known(http):
    _, connection = http
    connection.getresponse.return_value = response({"data": [None, ticket("two")]})

    first, second = send(FIRST, SECOND)

    assert (first.token, first.retryable) == (FIRST, True)
    assert (second.token, second.ticket_id) == (SECOND, "two")


def test_splits_batches_and_preserves_first_batch_when_second_fails(http):
    _, connection = http
    tokens = [f"fake-device-{i}" for i in range(101)]
    connection.getresponse.side_effect = [
        response({"data": [ticket(f"ticket-{i}") for i in range(100)]}),
        response({}, status=503),
    ]

    results = send(*tokens)

    assert [
        len(json.loads(call.kwargs["body"]))
        for call in connection.request.call_args_list
    ] == [
        100,
        1,
    ]
    assert [r.token for r in results] == tokens
    assert [r.ticket_id for r in results[:-1]] == [f"ticket-{i}" for i in range(100)]
    assert results[-1].retryable


def test_no_recipients_means_no_http_request(http):
    factory, _ = http
    assert send() == []
    factory.assert_not_called()


def test_sender_selection_uses_settings(monkeypatch, http):
    _, connection = http
    monkeypatch.delenv("PUSH_SENDER", raising=False)
    get_settings.cache_clear()
    try:
        assert isinstance(push.build_push_sender(), push.LoggingPushSender)
        monkeypatch.setenv("PUSH_SENDER", "expo")
        monkeypatch.setenv("EXPO_PUSH_TIMEOUT_SECONDS", "3.5")
        monkeypatch.setenv("EXPO_PUSH_ACCESS_TOKEN", "  ")
        get_settings.cache_clear()
        sender = push.build_push_sender()
        assert isinstance(sender, push.ExpoPushSender)
        connection.getresponse.return_value = response({"data": [ticket("one")]})
        sender.send(push.PushMessage([FIRST], "Title", "Body"))
        http[0].assert_called_once_with("exp.host", timeout=3.5)
        assert "Authorization" not in connection.request.call_args.kwargs["headers"]
    finally:
        get_settings.cache_clear()


@pytest.mark.parametrize("timeout", ["0", "-1", "nan", "inf"])
def test_invalid_timeout_is_rejected(monkeypatch, timeout):
    from app.core.config import Settings
    from pydantic import ValidationError

    monkeypatch.setenv("EXPO_PUSH_TIMEOUT_SECONDS", timeout)
    with pytest.raises(ValidationError, match="expo_push_timeout_seconds"):
        Settings(_env_file=None)


def approval(client, people, *tokens):
    organizer = people.add("Ece")
    attendee = people.add("Ali")
    item = new_listing(client, organizer)
    for token in tokens:
        register_device(client, attendee, token=token)
    request = joined(client, attendee, item["id"])
    act(client, organizer, request["id"], "approve")
    return attendee


def test_outbox_removes_only_unregistered_device_and_does_not_resend(
    client, people, session_factory, clock, http
):
    attendee = approval(client, people, FIRST, SECOND)
    _, connection = http

    def reply():
        if connection.request.call_args.args[1] == push.EXPO_RECEIPT_PATH:
            return response({"data": {"one": {"status": "ok"}}})
        messages = json.loads(connection.request.call_args.kwargs["body"])
        return response(
            {
                "data": [
                    ticket("one")
                    if message["to"] == FIRST
                    else rejection("DeviceNotRegistered")
                    for message in messages
                ]
            }
        )

    connection.getresponse.side_effect = reply
    sender = push.ExpoPushSender()

    assert deliver(session_factory, sender) == 0
    assert deliver(session_factory, sender) == 0
    with session_factory() as db:
        assert list(db.scalars(select(PushToken.token))) == [FIRST]
        assert tuple(db.execute(APPROVAL_PUSH).one()) == ("pending", 0)
    assert connection.request.call_count == 1
    clock.advance(minutes=15)
    assert deliver(session_factory, sender) == 1
    assert connection.request.call_count == 2
    with session_factory() as db:
        assert tuple(db.execute(APPROVAL_PUSH).one()) == ("sent", 0)
    assert (
        notifications(client, attendee)["items"][0]["type"] == "join_request_approved"
    )


def test_outbox_does_not_delete_a_token_registered_to_another_user_during_send(
    client, people, session_factory, clock, http
):
    approval(client, people, FIRST)
    new_owner = people.add("Veli")
    _, connection = http

    def reply():
        clock.advance(minutes=1)
        register_device(client, new_owner, token=FIRST)
        return response({"data": [rejection("DeviceNotRegistered")]})

    connection.getresponse.side_effect = reply

    assert deliver(session_factory, push.ExpoPushSender()) == 0
    with session_factory() as db:
        assert db.get(PushToken, FIRST) is not None
        assert tuple(db.execute(APPROVAL_PUSH).one()) == ("failed", 0)


@pytest.mark.parametrize(
    ("status", "expected"),
    [(503, ("pending", 1)), (429, ("pending", 1)), (400, ("failed", 0))],
)
def test_outbox_retries_temporary_http_errors_only(
    client, people, session_factory, clock, http, status, expected
):
    attendee = approval(client, people, FIRST)
    _, connection = http
    connection.getresponse.side_effect = [
        response({}, status=status),
        response({"data": [ticket("one")]}),
    ]
    sender = push.ExpoPushSender()

    assert deliver(session_factory, sender) == 0
    with session_factory() as db:
        assert tuple(db.execute(APPROVAL_PUSH).one()) == expected
    assert (
        notifications(client, attendee)["items"][0]["type"] == "join_request_approved"
    )
    assert deliver(session_factory, sender) == 0
    clock.advance(minutes=1)
    assert deliver(session_factory, sender) == 0
    assert connection.request.call_count == (1 if status == 400 else 2)


def test_outbox_retries_only_the_failed_device_and_waits_for_both_receipts(
    client, people, session_factory, clock, http
):
    approval(client, people, FIRST, SECOND)
    _, connection = http

    def reply():
        path = connection.request.call_args.args[1]
        payload = json.loads(connection.request.call_args.kwargs["body"])
        if path == push.EXPO_RECEIPT_PATH:
            return response({"data": {key: {"status": "ok"} for key in payload["ids"]}})
        return response(
            {
                "data": [
                    ticket("one")
                    if msg["to"] == FIRST
                    else rejection("MessageRateExceeded")
                    if len(payload) == 2
                    else ticket("two")
                    for msg in payload
                ]
            }
        )

    connection.getresponse.side_effect = reply
    sender = push.ExpoPushSender()
    assert deliver(session_factory, sender) == 0
    with session_factory() as db:
        assert set(db.scalars(select(PushDelivery.ticket_id))) == {"one", None}
    clock.advance(minutes=1)
    assert deliver(session_factory, sender) == 0
    assert [
        m["to"] for m in json.loads(connection.request.call_args.kwargs["body"])
    ] == [SECOND]
    clock.advance(minutes=14)
    assert deliver(session_factory, sender) == 0
    assert json.loads(connection.request.call_args.kwargs["body"]) == {"ids": ["one"]}
    clock.advance(minutes=1)
    assert deliver(session_factory, sender) == 1
    assert json.loads(connection.request.call_args.kwargs["body"]) == {"ids": ["two"]}
    assert deliver(session_factory, sender) == 0
    assert [call.args[1] for call in connection.request.call_args_list] == [
        push.EXPO_SEND_PATH,
        push.EXPO_SEND_PATH,
        push.EXPO_RECEIPT_PATH,
        push.EXPO_RECEIPT_PATH,
    ]


def test_missing_receipt_is_polled_again_without_resending(
    client, people, session_factory, clock, http
):
    approval(client, people, FIRST)
    _, connection = http
    connection.getresponse.side_effect = [
        response({"data": [ticket("one")]}),
        response({"data": {}}),
        response({"data": {"one": {"status": "ok"}}}),
    ]
    sender = push.ExpoPushSender()

    assert deliver(session_factory, sender) == 0
    clock.advance(minutes=15)
    assert deliver(session_factory, sender) == 0
    clock.advance(minutes=5)
    assert deliver(session_factory, sender) == 1
    assert [call.args[1] for call in connection.request.call_args_list] == [
        push.EXPO_SEND_PATH,
        push.EXPO_RECEIPT_PATH,
        push.EXPO_RECEIPT_PATH,
    ]


@pytest.mark.parametrize("reregister", [False, True])
def test_device_not_registered_receipt_only_removes_the_original_registration(
    client, people, session_factory, clock, http, reregister
):
    approval(client, people, FIRST)
    _, connection = http
    connection.getresponse.side_effect = [
        response({"data": [ticket("one")]}),
        response({"data": {"one": rejection("DeviceNotRegistered")}}),
    ]
    sender = push.ExpoPushSender()

    assert deliver(session_factory, sender) == 0
    clock.advance(minutes=1)
    if reregister:
        register_device(client, people.add("Veli"), token=FIRST)
    clock.advance(minutes=14)
    assert deliver(session_factory, sender) == 0
    with session_factory() as db:
        assert tuple(db.execute(APPROVAL_PUSH).one()) == ("failed", 0)
        assert (db.get(PushToken, FIRST) is not None) == reregister


def test_retry_skips_a_device_that_changed_accounts(
    client, people, session_factory, clock, http
):
    approval(client, people, FIRST)
    _, connection = http
    connection.getresponse.return_value = response({}, status=503)
    sender = push.ExpoPushSender()

    assert deliver(session_factory, sender) == 0
    register_device(client, people.add("Veli"), token=FIRST)
    clock.advance(minutes=1)
    assert deliver(session_factory, sender) == 0
    assert connection.request.call_count == 1
    with session_factory() as db:
        assert tuple(db.execute(APPROVAL_PUSH).one()) == ("skipped", 1)


def test_pref_disabled_skips_expo_http(client, people, session_factory, http):
    attendee = approval(client, people, FIRST)
    reply = client.put(
        f"{API}/users/me/notification-preferences",
        json={"push": [{"type": "join_request_approved", "enabled": False}]},
        headers=attendee,
    )
    assert reply.status_code == 200

    assert deliver(session_factory, push.ExpoPushSender()) == 0
    http[0].assert_not_called()
    assert (
        notifications(client, attendee)["items"][0]["type"] == "join_request_approved"
    )
