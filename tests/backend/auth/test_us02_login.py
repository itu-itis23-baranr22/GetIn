"""US-02 — Sign in and sign out (FR-02, NFR-03)."""

import bcrypt
import pytest
from sqlalchemy import text

from app.core.security import password_hash_needs_update

from .conftest import API, PASSWORD, assert_problem, auth_header, login, register

TOO_MANY = "Too many attempts, please try again in 15 minutes"
WRONG = "Email address or password is wrong"


@pytest.fixture
def registered(client):
    response = register(client)
    assert response.status_code == 201, response.text
    return response.json()


def fail_login(client, email="deniz@example.com", times=5):
    for _ in range(times):
        assert login(client, email=email, password="wrong-password").status_code == 401


def test_us02_s1_successful_sign_in(client, registered):
    response = login(client)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["tokenType"] == "bearer"
    assert body["user"]["email"] == "deniz@example.com"
    me = client.get(f"{API}/users/me", headers=auth_header(body["accessToken"]))
    assert me.status_code == 200


def test_us02_s2_wrong_password(client, registered):
    response = login(client, password="wrong-password")

    body = assert_problem(response, 401, "INVALID_CREDENTIALS")
    assert body["detail"] == WRONG
    assert "accessToken" not in body


def test_us02_s2_unknown_email_gets_the_same_answer(client, registered):
    response = login(client, email="nobody@example.com")

    body = assert_problem(response, 401, "INVALID_CREDENTIALS")
    assert body["detail"] == WRONG


def test_us02_s3_expired_session(client, registered, clock):
    token = login(client).json()["accessToken"]

    clock.advance(hours=23, minutes=59)
    assert client.get(f"{API}/users/me", headers=auth_header(token)).status_code == 200

    clock.advance(minutes=2)
    response = client.get(f"{API}/users/me", headers=auth_header(token))
    assert_problem(response, 401, "UNAUTHENTICATED")
    assert response.headers["www-authenticate"] == "Bearer"


def test_us02_s4_letter_case_of_the_email_address(client, registered):
    assert login(client, email="DENIZ@example.com").status_code == 200


def test_us02_s5_too_many_failed_attempts(client, registered, clock):
    fail_login(client)

    response = login(client, password=PASSWORD)

    body = assert_problem(response, 429, "TOO_MANY_LOGIN_ATTEMPTS")
    assert body["detail"] == TOO_MANY
    assert 0 < int(response.headers["retry-after"]) <= 15 * 60


def test_us02_s5_same_message_for_an_unregistered_address(client, registered, clock):
    fail_login(client, email="nobody@example.com")

    response = login(client, email="nobody@example.com")

    body = assert_problem(response, 429, "TOO_MANY_LOGIN_ATTEMPTS")
    assert body["detail"] == TOO_MANY


def test_us02_s5_lock_ends_after_15_minutes(client, registered, clock):
    fail_login(client)
    clock.advance(minutes=14, seconds=59)
    assert login(client).status_code == 429

    clock.advance(seconds=1)
    assert login(client).status_code == 200


def test_us02_s5_failures_older_than_15_minutes_are_not_counted(client, registered, clock):
    fail_login(client, times=4)
    clock.advance(minutes=15, seconds=1)
    fail_login(client, times=1)

    assert login(client).status_code == 200


def test_us02_s5_successful_sign_in_resets_the_count(client, registered, clock):
    fail_login(client, times=4)
    assert login(client).status_code == 200
    fail_login(client, times=1)

    assert login(client).status_code == 200


def test_us02_s5_lock_applies_only_to_that_account(client, registered, clock):
    assert register(client, email="ece@example.com").status_code == 201
    fail_login(client)

    assert login(client, email="ece@example.com").status_code == 200


def test_us02_s6_sign_out_ends_the_session_on_the_server(client, registered):
    token = login(client).json()["accessToken"]

    assert client.post(f"{API}/auth/logout", headers=auth_header(token)).status_code == 204

    # The same token, e.g. copied from the phone, is refused.
    response = client.get(f"{API}/users/me", headers=auth_header(token))
    assert_problem(response, 401, "UNAUTHENTICATED")


def test_us02_s6_other_sessions_stay_signed_in(client, registered):
    phone = login(client).json()["accessToken"]
    laptop = login(client).json()["accessToken"]

    client.post(f"{API}/auth/logout", headers=auth_header(phone))

    assert client.get(f"{API}/users/me", headers=auth_header(laptop)).status_code == 200


def test_sign_out_requires_sign_in(client):
    assert_problem(client.post(f"{API}/auth/logout"), 401, "UNAUTHENTICATED")


def _stored_hash(session_factory, email="deniz@example.com") -> str:
    with session_factory() as db:
        return db.execute(
            text("SELECT password_hash FROM users WHERE email = :e"), {"e": email}
        ).scalar_one()


def _store_hash(session_factory, password_hash: str, email="deniz@example.com") -> None:
    with session_factory() as db:
        db.execute(
            text("UPDATE users SET password_hash = :h WHERE email = :e"),
            {"h": password_hash, "e": email},
        )
        db.commit()


def test_163_hash_with_an_old_cost_is_renewed_on_sign_in(client, registered, session_factory):
    # Maliyet düşürüldü (#163): eski maliyetle saklanan hash, ilk başarılı girişte yenilenir.
    _store_hash(
        session_factory, bcrypt.hashpw(PASSWORD.encode(), bcrypt.gensalt(rounds=5)).decode()
    )

    assert login(client).status_code == 200

    renewed = _stored_hash(session_factory)
    assert renewed.startswith("$2b$04$")
    assert login(client).status_code == 200


def test_163_wrong_password_does_not_touch_the_hash(client, registered, session_factory):
    old = bcrypt.hashpw(PASSWORD.encode(), bcrypt.gensalt(rounds=5)).decode()
    _store_hash(session_factory, old)

    assert login(client, password="wrong-password").status_code == 401

    assert _stored_hash(session_factory) == old


def test_163_hash_with_the_current_cost_is_kept(client, registered, session_factory):
    before = _stored_hash(session_factory)

    assert login(client).status_code == 200

    assert _stored_hash(session_factory) == before


@pytest.mark.parametrize(
    ("password_hash", "expected"),
    [("$2b$04$abc", False), ("$2b$12$abc", True), ("$2a$10$abc", True), ("not-a-hash", False)],
)
def test_163_password_hash_needs_update(client, password_hash, expected):
    assert password_hash_needs_update(password_hash) is expected
