"""Brevo e-posta göndericisi (#37; FR-05, FR-07, NFR-05, NFR-11). Ağ kullanılmaz: HTTPSConnection
sahtesiyle değiştirilir."""

import json
import logging
import ssl
from http.client import HTTPSConnection, RemoteDisconnected

import pytest
from pydantic import ValidationError

from app.api.deps import get_email_sender
from app.core.config import Settings, get_settings
from app.services import email
from app.services.email import (
    BrevoEmailSender,
    ConsoleEmailSender,
    EmailMessage,
    EmailSendError,
    build_email_sender,
    password_reset_email,
    send_safely,
)

from ..auth.conftest import API, register

KEY = "xkeysib-secret-key"
TO = "deniz@itu.edu.tr"
MESSAGE = EmailMessage(
    to=TO, subject="Konu: şifre", text="https://getin.example/x?token=gizli-link"
)
SECRETS = (KEY, TO, "gizli-link")


class FakeBrevo:
    def __init__(self) -> None:
        self.status, self.body, self.error = 201, b'{"messageId": "<1@brevo>"}', None
        self.requests: list[dict] = []
        self.opened: list[tuple] = []
        self.closed = 0

    def connection(self, host, timeout=None, **kwargs):
        self.opened.append((host, timeout))
        return FakeConnection(self)


class FakeConnection:
    def __init__(self, brevo: FakeBrevo) -> None:
        self.brevo = brevo

    def request(self, method, path, body=None, headers=None):
        if isinstance(self.brevo.error, Exception):
            raise self.brevo.error
        self.brevo.requests.append(
            {"method": method, "path": path, "json": json.loads(body), "headers": headers}
        )

    def getresponse(self):
        return FakeResponse(self.brevo.status, self.brevo.body)

    def close(self):
        self.brevo.closed += 1


class FakeResponse:
    def __init__(self, status, body):
        self.status, self._body = status, body

    def read(self, amount=-1):
        return self._body[:amount] if amount >= 0 else self._body


@pytest.fixture
def brevo(monkeypatch) -> FakeBrevo:
    fake = FakeBrevo()
    monkeypatch.setattr(email, "HTTPSConnection", fake.connection)
    return fake


def sender(**kwargs) -> BrevoEmailSender:
    return BrevoEmailSender(KEY, "noreply@getin.example", "GetIn", **kwargs)


# ───────── istek ─────────


def test_request_follows_the_brevo_api(brevo):
    sender(timeout=7).send(MESSAGE)

    assert brevo.opened == [("api.brevo.com", 7)]
    assert brevo.requests == [
        {
            "method": "POST",
            "path": "/v3/smtp/email",
            "headers": {
                "api-key": KEY,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            # Düz metin; htmlContent yok, sandbox yok.
            "json": {
                "sender": {"name": "GetIn", "email": "noreply@getin.example"},
                "to": [{"email": TO}],
                "subject": "Konu: şifre",
                "textContent": MESSAGE.text,
            },
        }
    ]
    assert brevo.closed == 1


def test_sandbox_asks_brevo_not_to_send(brevo):
    sender(sandbox=True).send(MESSAGE)

    assert brevo.requests[0]["json"]["headers"] == {"X-Sib-Sandbox": "drop"}


@pytest.mark.parametrize("status", [201, 202])
def test_accepted(brevo, status):
    brevo.status, brevo.body = status, b"not json"

    sender().send(MESSAGE)  # gövdeye bakılmaz


# ───────── hatalar ─────────


@pytest.mark.parametrize(
    "status,body,expected",
    [
        (401, b'{"message": "Key not found", "code": "unauthorized"}', "HTTP 401, unauthorized"),
        (400, b'{"code": "invalid_parameter", "message": "x"}', "HTTP 400, invalid_parameter"),
        (402, b'{"code": "not_enough_credits"}', "HTTP 402, not_enough_credits"),
        (429, b"", "HTTP 429, no code"),
        (500, b"<html>", "HTTP 500, no code"),
        (503, b"[" * 100_000, "HTTP 503, no code"),
        (400, b'["list"]', "HTTP 400, no code"),
        (400, b'{"code": 5}', "HTTP 400, no code"),
        (200, b"{}", "HTTP 200, no code"),
        (302, b"", "HTTP 302, no code"),
        # `code` alanı bile güvenilir değil: adres ya da satır sonu loga geçmez.
        (400, b'{"code": "bad deniz@itu.edu.tr"}', "HTTP 400, no code"),
        (400, b'{"code": "x\\nforged log line"}', "HTTP 400, no code"),
    ],
)
def test_refused(brevo, status, body, expected):
    brevo.status, brevo.body = status, body

    with pytest.raises(EmailSendError) as error:
        sender().send(MESSAGE)

    assert str(error.value) == f"Brevo refused the email ({expected})"
    assert brevo.closed == 1


@pytest.mark.parametrize(
    "error",
    [
        TimeoutError(),
        ConnectionRefusedError(),
        ssl.SSLCertVerificationError("bad certificate"),
        RemoteDisconnected("closed"),
        OSError("getaddrinfo failed"),
        ValueError(f"Invalid header value b'{KEY}\\n'"),
    ],
)
def test_unavailable(brevo, error):
    brevo.error = error

    with pytest.raises(EmailSendError, match=f"Brevo unavailable .{type(error).__name__}.") as info:
        sender().send(MESSAGE)

    # Asıl hata zincire yazılmaz: metni anahtarı içerebilir.
    assert info.value.__cause__ is None
    assert info.value.__suppress_context__
    assert brevo.closed == 1


def test_certificates_are_checked():
    """HTTPSConnection varsayılan bağlamla kurulur: sertifika ve sunucu adı denetlenir."""
    context = HTTPSConnection("api.brevo.com")._context
    assert context.verify_mode is ssl.CERT_REQUIRED
    assert context.check_hostname


@pytest.mark.parametrize("failure", ["refused", "unavailable", "bad_key"])
def test_failure_is_logged_without_personal_data(brevo, caplog, failure):
    """NFR-11: istek bozulmaz. NFR-05: loga alıcı, link, anahtar ve Brevo'nun metni düşmez."""
    if failure == "refused":
        brevo.status = 400
        brevo.body = json.dumps({"code": "invalid_parameter", "message": f"{TO} {KEY}"}).encode()
    elif failure == "unavailable":
        brevo.error = OSError(f"cannot reach for {TO}")
    else:
        brevo.error = ValueError(f"Invalid header value b'{KEY}'")

    with caplog.at_level(logging.DEBUG):
        send_safely(sender(), MESSAGE)

    assert "email could not be sent: Konu: şifre" in caplog.text
    for secret in SECRETS:
        assert secret not in caplog.text
        assert secret not in repr(MESSAGE)


# ───────── ayarlar ─────────


@pytest.fixture
def settings_env(monkeypatch):
    def apply(**values):
        for name, value in values.items():
            monkeypatch.setenv(name, value)
        get_settings.cache_clear()
        get_email_sender.cache_clear()

    yield apply
    get_settings.cache_clear()
    get_email_sender.cache_clear()


def test_brevo_is_used_when_the_key_is_set(brevo, settings_env):
    settings_env(
        BREVO_API_KEY=f"  {KEY}\n",
        EMAIL_FROM=" noreply@getin.example ",
        EMAIL_FROM_NAME="GetIn İTÜ",
        EMAIL_TIMEOUT_SECONDS="3",
    )

    build_email_sender().send(MESSAGE)

    assert brevo.opened == [("api.brevo.com", 3)]
    [request] = brevo.requests
    assert request["headers"]["api-key"] == KEY
    assert request["json"]["sender"] == {"name": "GetIn İTÜ", "email": "noreply@getin.example"}


@pytest.mark.parametrize("key", ["", "   "])
@pytest.mark.parametrize("environment", ["development", "production"])
def test_without_a_key_nothing_is_sent(brevo, settings_env, key, environment):
    settings_env(
        BREVO_API_KEY=key,
        ENVIRONMENT=environment,
        JWT_SECRET="x" * 40,
        EMAIL_HASH_KEY="y" * 40,
        EMAIL_FROM="",
        EMAIL_FROM_NAME="",
        EMAIL_TIMEOUT_SECONDS="",
    )

    chosen = build_email_sender()

    assert isinstance(chosen, ConsoleEmailSender)
    assert chosen.production is (environment == "production")
    chosen.send(MESSAGE)
    assert brevo.opened == []


@pytest.mark.parametrize(
    "values,words",
    [
        ({"brevo_api_key": KEY, "email_from": ""}, "EMAIL_FROM must be set"),
        ({"brevo_api_key": KEY, "email_from": "not an address"}, "email_from"),
        ({"email_timeout_seconds": "0"}, "email_timeout_seconds"),
        ({"email_timeout_seconds": "inf"}, "email_timeout_seconds"),
    ],
)
def test_wrong_settings_stop_the_start_without_showing_the_key(values, words):
    with pytest.raises(ValidationError) as error:
        Settings(**values)

    assert words in str(error.value)
    assert KEY not in str(error.value)
    assert "xkeysib" not in str(error.value)


def test_setting_errors_show_no_other_secrets():
    """Render logunda görünen açılış hatası veritabanı adresini veya sırları içermez."""
    with pytest.raises(ValidationError) as error:
        Settings(
            environment="production",
            jwt_secret="change-me",
            database_url="postgresql://getin:db-password@host/db",
            email_hash_key="hash-key-value",
        )

    assert "JWT_SECRET must be set" in str(error.value)
    assert "db-password" not in str(error.value)
    assert "hash-key-value" not in str(error.value)
    assert "input_value" not in str(error.value)


def test_key_is_not_in_the_settings_repr():
    settings = Settings(brevo_api_key=KEY, email_from="noreply@getin.example")

    assert KEY not in repr(settings)


# ───────── uçtan uca ─────────


@pytest.mark.parametrize("status", [201, 500])
def test_password_reset_email_goes_through_brevo(client, clock, brevo, settings_env, status):
    """FR-05, NFR-11: Brevo hata verse de yanıt 202'dir ve aynıdır."""
    settings_env(BREVO_API_KEY=KEY, EMAIL_FROM="noreply@getin.example")
    # Klasördeki sahte posta kutusu yerine gerçek seçim (get_email_sender) kullanılır.
    client.app.dependency_overrides.pop(get_email_sender, None)
    register(client, email=TO)
    brevo.status = status

    response = client.post(f"{API}/auth/password-reset/request", json={"email": TO})

    assert response.status_code == 202
    [request] = brevo.requests
    assert request["json"]["to"] == [{"email": TO}]
    assert "/reset-password?token=" in request["json"]["textContent"]


def test_console_sender_does_not_log_the_recipient_in_production(caplog):
    with caplog.at_level(logging.INFO):
        ConsoleEmailSender(production=True).send(password_reset_email(TO, "secret-token"))

    assert "no email provider configured" in caplog.text
    assert TO not in caplog.text
    assert "secret-token" not in caplog.text
