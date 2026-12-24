"""US-01 — Register an account (FR-01, FR-58, NFR-01, NFR-19)."""

import pytest
from sqlalchemy import text

from .conftest import API, PASSWORD, assert_problem, auth_header, count_users, register


def field_errors(body: dict) -> dict[str, str]:
    return {error["field"]: error["message"] for error in body["errors"]}


def test_us01_s1_successful_registration(client, session_factory):
    response = register(client)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["tokenType"] == "bearer"
    assert body["expiresAt"].endswith("+03:00")
    assert body["user"]["email"] == "deniz@example.com"
    assert body["user"]["displayName"] == "Deniz Yılmaz"
    assert body["user"]["isModerator"] is False

    with session_factory() as db:
        role = db.execute(text("SELECT role FROM users")).scalar_one()
    assert role == "participant"

    # "And I am signed in": the returned token opens a protected endpoint.
    me = client.get(f"{API}/users/me", headers=auth_header(body["accessToken"]))
    assert me.status_code == 200
    assert me.json()["email"] == "deniz@example.com"


def test_us01_s1_email_is_stored_trimmed_and_lower_case(client, session_factory):
    response = register(client, email="  Deniz@Example.COM ")

    assert response.status_code == 201, response.text
    with session_factory() as db:
        email = db.execute(text("SELECT email FROM users")).scalar_one()
    assert email == "deniz@example.com"


@pytest.mark.parametrize("name", ["", "   ", "x" * 61], ids=["empty", "blank", "61"])
def test_us01_invalid_name_is_refused(client, session_factory, name):
    body = assert_problem(register(client, name=name), 422, "VALIDATION_FAILED")

    assert "name" in field_errors(body)
    assert count_users(session_factory) == 0


@pytest.mark.parametrize("length", [1, 60])
def test_us01_name_of_1_and_60_characters_is_accepted(client, length):
    response = register(client, name="x" * length)

    assert response.status_code == 201, response.text
    assert response.json()["user"]["displayName"] == "x" * length


@pytest.mark.parametrize("email", ["", "deniz", "deniz@", "@example.com", "deniz@ex ample.com"])
def test_us01_malformed_email_is_refused(client, session_factory, email):
    body = assert_problem(register(client, email=email), 422, "VALIDATION_FAILED")

    assert "email" in field_errors(body)
    assert count_users(session_factory) == 0


def test_us01_s2_email_already_in_use_in_any_letter_case(client, session_factory):
    assert register(client).status_code == 201

    response = register(client, email="Deniz@Example.com")

    body = assert_problem(response, 409, "EMAIL_ALREADY_REGISTERED")
    assert body["detail"] == "This email address is already in use"
    assert count_users(session_factory) == 1


def test_us01_s3_password_too_short(client, session_factory):
    response = register(client, password="1234567")

    body = assert_problem(response, 422, "VALIDATION_FAILED")
    assert "at least 8 characters" in field_errors(body)["password"]
    assert count_users(session_factory) == 0


def test_us01_s3_password_of_exactly_8_characters_is_accepted(client):
    assert register(client, password="12345678").status_code == 201


def test_us01_s4_age_not_declared(client, session_factory):
    response = register(client, isAdult=False)

    body = assert_problem(response, 422, "VALIDATION_FAILED")
    assert "GetIn is only for adults" in field_errors(body)["isAdult"]
    assert count_users(session_factory) == 0


def test_us01_s4_age_declaration_missing(client, session_factory):
    body = {
        "name": "Deniz Yılmaz",
        "email": "deniz@example.com",
        "password": PASSWORD,
        "privacyNoticeAccepted": True,
    }
    response = client.post(f"{API}/auth/register", json=body)

    problem = assert_problem(response, 422, "VALIDATION_FAILED")
    assert "GetIn is only for adults" in field_errors(problem)["isAdult"]
    assert count_users(session_factory) == 0


def test_privacy_notice_must_be_acknowledged(client, session_factory):
    # NFR-19: no account without the KVKK acknowledgement.
    response = register(client, privacyNoticeAccepted=False)

    body = assert_problem(response, 422, "VALIDATION_FAILED")
    assert "privacyNoticeAccepted" in field_errors(body)
    assert count_users(session_factory) == 0


def test_password_longer_than_72_bytes_is_refused(client, session_factory):
    # bcrypt only uses the first 72 bytes; "ş" is 2 bytes in UTF-8 (37 × 2 = 74 bytes).
    response = register(client, password="ş" * 37)

    body = assert_problem(response, 422, "VALIDATION_FAILED")
    assert "72 bytes" in field_errors(body)["password"]
    assert count_users(session_factory) == 0


def test_password_of_exactly_72_bytes_is_accepted(client):
    assert register(client, password="ş" * 36).status_code == 201


def test_password_is_stored_only_as_bcrypt_hash(client, session_factory):
    # NFR-01: no plaintext password in the database or in any response.
    response = register(client)

    assert PASSWORD not in response.text
    with session_factory() as db:
        stored = db.execute(text("SELECT password_hash FROM users")).scalar_one()
    assert stored != PASSWORD
    assert stored.startswith("$2b$")
