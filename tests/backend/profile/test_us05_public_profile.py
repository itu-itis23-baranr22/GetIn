"""US-05 — View another user's public profile (FR-53.1, FR-53.2)."""

import uuid

from sqlalchemy import select, text

from app.models.university import University
from app.models.user import User

from .conftest import API, assert_problem, patch_me, signed_in

# Contract schema PublicProfile.
PUBLIC_FIELDS = {
    "id",
    "displayName",
    "photoUrl",
    "bio",
    "interests",
    "verifiedStudent",
    "trust",
    "memberSince",
    "isBlockedByMe",
}


def other_user(client, categories) -> tuple[str, dict[str, str]]:
    """Registers Ece with a filled profile; returns her id and her Authorization header."""
    headers = signed_in(client, name="Ece Kaya", email="ece@example.com")
    response = patch_me(
        client,
        headers,
        {
            "photoUrl": "https://cdn.example.com/avatars/ece.jpg",
            "bio": "Hafta sonları doğa yürüyüşü ve bouldering.",
            "interests": [
                {"categoryId": categories["hiking"], "experienceLevel": "advanced"},
                {"categoryId": categories["climbing"], "experienceLevel": "beginner"},
            ],
        },
    )
    assert response.status_code == 200, response.text
    return response.json()["id"], headers


def test_us05_s1_public_profile_content(client, categories):
    ece_id, _ = other_user(client, categories)
    headers = signed_in(client)

    response = client.get(f"{API}/users/{ece_id}", headers=headers)

    assert response.status_code == 200, response.text
    profile = response.json()
    assert profile["id"] == ece_id
    assert profile["displayName"] == "Ece Kaya"
    assert profile["photoUrl"] == "https://cdn.example.com/avatars/ece.jpg"
    assert profile["bio"] == "Hafta sonları doğa yürüyüşü ve bouldering."
    assert profile["interests"] == [
        {
            "categoryId": categories["climbing"],
            "categoryName": "Climbing",
            "experienceLevel": "beginner",
        },
        {
            "categoryId": categories["hiking"],
            "categoryName": "Hiking",
            "experienceLevel": "advanced",
        },
    ]
    # Ece has not verified a university address. Trust score and "Often cancels" (#49) come later.
    assert profile["verifiedStudent"] is None
    assert profile["trust"] == {
        "score": None,
        "ratingCount": 0,
        "isNewMember": True,
        "oftenCancels": False,
    }
    assert profile["isBlockedByMe"] is False
    assert profile["memberSince"].endswith("+03:00")


def test_us05_s1_verified_student_badge(client, categories, session_factory):
    ece_id, _ = other_user(client, categories)
    university_id = uuid.uuid4()
    with session_factory() as db:
        db.add(University(id=university_id, name="İstanbul Teknik Üniversitesi"))
        ece = db.scalar(select(User).where(User.email == "ece@example.com"))
        ece.verified_university_id = university_id
        db.commit()

    profile = client.get(f"{API}/users/{ece_id}", headers=signed_in(client)).json()

    # FR-08: only the university is shown, never the university address.
    assert profile["verifiedStudent"] == {
        "universityId": str(university_id),
        "universityName": "İstanbul Teknik Üniversitesi",
    }


def test_us05_s2_private_data_is_hidden(client, categories):
    ece_id, _ = other_user(client, categories)
    headers = signed_in(client)

    response = client.get(f"{API}/users/{ece_id}", headers=headers)

    assert set(response.json()) == PUBLIC_FIELDS
    assert "ece@example.com" not in response.text
    assert "bioStatus" not in response.text
    assert "location" not in response.text.lower()


def test_us05_s2_own_public_profile_has_no_email_either(client):
    headers = signed_in(client)
    my_id = client.get(f"{API}/users/me", headers=headers).json()["id"]

    response = client.get(f"{API}/users/{my_id}", headers=headers)

    assert response.status_code == 200, response.text
    assert set(response.json()) == PUBLIC_FIELDS


def test_us05_s3_visitors_cannot_open_profiles(client, categories):
    ece_id, _ = other_user(client, categories)

    response = client.get(f"{API}/users/{ece_id}")

    assert_problem(response, 401, "UNAUTHENTICATED")
    assert "Ece" not in response.text


def test_us05_s3_visitors_get_401_even_for_unknown_users(client):
    assert_problem(client.get(f"{API}/users/{uuid.uuid4()}"), 401, "UNAUTHENTICATED")


def test_us05_unknown_user(client):
    headers = signed_in(client)

    response = client.get(f"{API}/users/{uuid.uuid4()}", headers=headers)

    assert_problem(response, 404, "NOT_FOUND")


def test_us05_user_id_must_be_a_uuid(client):
    headers = signed_in(client)

    response = client.get(f"{API}/users/not-a-uuid", headers=headers)

    body = assert_problem(response, 422, "VALIDATION_FAILED")
    assert [error["field"] for error in body["errors"]] == ["userId"]


def test_us05_removed_bio_is_hidden(client, categories, session_factory):
    ece_id, _ = other_user(client, categories)
    with session_factory() as db:
        db.execute(text("UPDATE users SET bio_status = 'removed' WHERE email = 'ece@example.com'"))
        db.commit()

    profile = client.get(f"{API}/users/{ece_id}", headers=signed_in(client)).json()

    assert profile["bio"] is None
