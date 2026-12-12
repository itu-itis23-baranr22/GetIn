"""US-41-S1, S2 (FR-52): moderatörün üniversite alan adı listesi ve herkese açık üniversite
listesi (tests/features/t05_school_email_verification.feature).

US-41-S3 (moderasyon anahtar kelimeleri) moderasyon API'siyle (#51) test edilecek.
"""

import pytest

from .conftest import (
    API,
    ITU,
    ITU_NAME,
    assert_problem,
    make_moderator,
    request_verification,
    sign_up,
    verify,
)

DOMAINS = f"{API}/moderation/university-domains"


@pytest.fixture
def moderator(client, clock, session_factory) -> dict[str, str]:
    headers = sign_up(client, "mod@example.com", "Moderatör")
    make_moderator(session_factory, "mod@example.com")
    return headers


def test_universities_are_listed_without_sign_in(client):
    response = client.get(f"{API}/universities")

    assert response.status_code == 200
    assert response.json() == {
        "items": [{"id": str(ITU), "name": ITU_NAME, "domains": ["itu.edu.tr"]}]
    }


def test_us41_s1_add_a_domain_of_a_new_university(client, moderator):
    student = sign_up(client, "ali@example.com")
    assert_problem(
        request_verification(client, student, "ali@boun.edu.tr"), 422, "UNRECOGNISED_DOMAIN"
    )

    response = client.post(
        DOMAINS,
        json={"domain": "boun.edu.tr", "universityName": "Boğaziçi Üniversitesi"},
        headers=moderator,
    )

    assert response.status_code == 201, response.text
    added = response.json()
    assert added["domain"] == "boun.edu.tr"
    assert added["university"]["name"] == "Boğaziçi Üniversitesi"
    assert request_verification(client, student, "ali@boun.edu.tr").status_code == 202


def test_us41_s1_add_a_second_domain_to_an_existing_university(client, moderator):
    response = client.post(
        DOMAINS,
        json={"domain": "@ITU.EDU.TR.example.org", "universityId": str(ITU)},
        headers=moderator,
    )

    assert response.status_code == 201, response.text
    assert response.json()["domain"] == "itu.edu.tr.example.org"
    universities = client.get(f"{API}/universities").json()["items"]
    assert universities[0]["domains"] == ["itu.edu.tr", "itu.edu.tr.example.org"]


def test_us41_s2_remove_a_domain(client, moderator, mailbox):
    verified = sign_up(client, "deniz@example.com")
    verify(client, verified, mailbox, "deniz@itu.edu.tr")
    domain_id = client.get(DOMAINS, headers=moderator).json()["items"][0]["id"]

    assert client.delete(f"{DOMAINS}/{domain_id}", headers=moderator).status_code == 204

    newcomer = sign_up(client, "ali@example.com")
    assert_problem(
        request_verification(client, newcomer, "ali@itu.edu.tr"), 422, "UNRECOGNISED_DOMAIN"
    )
    # Daha önce doğrulanmış öğrenci rozetini korur.
    assert client.get(f"{API}/users/me", headers=verified).json()["verifiedStudent"] is not None


def test_duplicate_domain(client, moderator):
    response = client.post(
        DOMAINS, json={"domain": "itu.edu.tr", "universityId": str(ITU)}, headers=moderator
    )

    assert_problem(response, 409, "ALREADY_EXISTS")


@pytest.mark.parametrize(
    "body",
    [
        {"domain": "not a domain", "universityId": str(ITU)},
        {"domain": "boun.edu.tr"},
        {"domain": "boun.edu.tr", "universityId": str(ITU), "universityName": "Boğaziçi"},
    ],
)
def test_invalid_domain_requests(client, moderator, body):
    assert_problem(client.post(DOMAINS, json=body, headers=moderator), 422, "VALIDATION_FAILED")


def test_unknown_university(client, moderator):
    response = client.post(
        DOMAINS,
        json={"domain": "boun.edu.tr", "universityId": "00000000-0000-4000-8000-000000000000"},
        headers=moderator,
    )

    assert_problem(response, 404, "NOT_FOUND")


def test_remove_unknown_domain(client, moderator):
    response = client.delete(f"{DOMAINS}/00000000-0000-4000-8000-000000000000", headers=moderator)

    assert_problem(response, 404, "NOT_FOUND")


def test_us03_domain_list_is_moderator_only(client, clock):
    participant = sign_up(client, "deniz@example.com")

    assert_problem(client.get(DOMAINS, headers=participant), 403, "FORBIDDEN")
    assert_problem(
        client.post(
            DOMAINS, json={"domain": "x.edu", "universityId": str(ITU)}, headers=participant
        ),
        403,
        "FORBIDDEN",
    )
    assert_problem(client.get(DOMAINS), 401, "UNAUTHENTICATED")
