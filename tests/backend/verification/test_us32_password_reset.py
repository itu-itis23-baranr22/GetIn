"""US-32 (FR-05) kabul testleri: e-postadaki linkle şifre sıfırlama
(tests/features/t04_user_management.feature)."""

import pytest

from .conftest import API, PASSWORD, assert_problem, auth_header, login, sign_up

NEW_PASSWORD = "n3w-s3cure-pass"


def request_reset(client, email: str):
    return client.post(f"{API}/auth/password-reset/request", json={"email": email})


def confirm_reset(client, token: str, new_password: str = NEW_PASSWORD):
    return client.post(
        f"{API}/auth/password-reset/confirm", json={"token": token, "newPassword": new_password}
    )


@pytest.fixture
def account(client, clock) -> dict[str, str]:
    return sign_up(client, "deniz@example.com")


def test_us32_s1_reset_the_password(client, account, mailbox):
    response = request_reset(client, "deniz@example.com")

    assert response.status_code == 202
    assert mailbox.sent[0].to == "deniz@example.com"
    assert "http://localhost:5173/reset-password?token=" in mailbox.sent[0].text

    assert confirm_reset(client, mailbox.last_token()).status_code == 204
    assert login(client, password=NEW_PASSWORD).status_code == 200
    assert_problem(login(client, password=PASSWORD), 401, "INVALID_CREDENTIALS")


def test_us32_s1_link_works_within_one_hour(client, account, mailbox, clock):
    request_reset(client, "deniz@example.com")
    clock.advance(minutes=59)

    assert confirm_reset(client, mailbox.last_token()).status_code == 204


def test_us32_s2_expired_link(client, account, mailbox, clock):
    request_reset(client, "deniz@example.com")
    clock.advance(hours=1)

    assert_problem(confirm_reset(client, mailbox.last_token()), 400, "RESET_TOKEN_INVALID")
    # Yeni link istenebilir.
    request_reset(client, "deniz@example.com")
    assert confirm_reset(client, mailbox.last_token()).status_code == 204


def test_us32_s2_used_link(client, account, mailbox):
    request_reset(client, "deniz@example.com")
    token = mailbox.last_token()
    confirm_reset(client, token)

    assert_problem(confirm_reset(client, token, "an0ther-pass"), 400, "RESET_TOKEN_INVALID")


def test_only_the_latest_link_is_valid(client, account, mailbox, clock):
    request_reset(client, "deniz@example.com")
    first = mailbox.last_token()
    clock.advance(minutes=1)
    request_reset(client, "deniz@example.com")

    assert_problem(confirm_reset(client, first), 400, "RESET_TOKEN_INVALID")


def test_unregistered_address_gets_the_same_answer(client, account, mailbox):
    """FR-05: yanıt, adresin kayıtlı olup olmadığını ele vermez."""
    known = request_reset(client, "deniz@example.com")
    unknown = request_reset(client, "nobody@example.com")
    malformed = request_reset(client, "not-an-email")

    assert known.status_code == unknown.status_code == malformed.status_code == 202
    assert known.content == unknown.content == malformed.content
    assert [m.to for m in mailbox.sent] == ["deniz@example.com"]


def test_address_is_compared_without_case(client, account, mailbox):
    request_reset(client, " Deniz@Example.com ")

    assert [m.to for m in mailbox.sent] == ["deniz@example.com"]


def test_existing_sessions_are_signed_out(client, account, mailbox, clock):
    """Sözleşme: şifre değişince mevcut oturumlar geçersiz olur."""
    assert client.get(f"{API}/users/me", headers=account).status_code == 200
    clock.advance(seconds=1)
    request_reset(client, "deniz@example.com")
    confirm_reset(client, mailbox.last_token())

    assert_problem(client.get(f"{API}/users/me", headers=account), 401, "UNAUTHENTICATED")
    new_token = login(client, password=NEW_PASSWORD).json()["accessToken"]
    assert client.get(f"{API}/users/me", headers=auth_header(new_token)).status_code == 200


@pytest.mark.parametrize("password", ["short", "ş" * 37])
def test_new_password_follows_the_registration_rules(client, account, mailbox, password):
    request_reset(client, "deniz@example.com")

    response = confirm_reset(client, mailbox.last_token(), password)

    body = assert_problem(response, 422, "VALIDATION_FAILED")
    assert body["errors"][0]["field"] == "newPassword"
    # Geçersiz şifre linki harcamaz.
    assert confirm_reset(client, mailbox.last_token()).status_code == 204


def test_at_most_one_reset_email_per_minute(client, account, mailbox, clock):
    """Aynı hesaba art arda sınırsız sıfırlama e-postası gönderilmesin; yanıt hep aynı."""
    assert request_reset(client, "deniz@example.com").status_code == 202
    assert request_reset(client, "deniz@example.com").status_code == 202
    assert len(mailbox.sent) == 1

    clock.advance(seconds=59)
    request_reset(client, "deniz@example.com")
    assert len(mailbox.sent) == 1

    clock.advance(seconds=1)
    request_reset(client, "deniz@example.com")
    assert len(mailbox.sent) == 2


def test_console_sender_hides_tokens_in_production(caplog):
    """Gerçek sağlayıcı bağlanmadan production'a çıkılırsa linkler loglara düşmesin."""
    from app.services.email import ConsoleEmailSender, password_reset_email

    message = password_reset_email("deniz@example.com", "secret-token-123")
    with caplog.at_level("INFO"):
        ConsoleEmailSender(production=True).send(message)
        ConsoleEmailSender(production=False).send(message)

    production, development = [r.getMessage() for r in caplog.records if r.levelname == "INFO"]
    assert "secret-token-123" not in production and "token=<hidden>" in production
    assert "secret-token-123" in development
