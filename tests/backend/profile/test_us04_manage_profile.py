"""US-04 — Manage my profile (FR-04)."""

import uuid

import pytest

from .conftest import API, assert_problem, field_errors, get_me, patch_me, signed_in


def test_us04_s1_add_interest_with_experience_level(client, categories):
    headers = signed_in(client)
    body = {"interests": [{"categoryId": categories["hiking"], "experienceLevel": "intermediate"}]}

    response = patch_me(client, headers, body)

    assert response.status_code == 200, response.text
    expected = [
        {
            "categoryId": categories["hiking"],
            "categoryName": "Hiking",
            "experienceLevel": "intermediate",
        }
    ]
    assert response.json()["interests"] == expected
    # "Then my profile shows 'hiking — intermediate'"
    assert get_me(client, headers)["interests"] == expected


def test_us04_s1_interests_replace_the_whole_list(client, categories):
    headers = signed_in(client)
    patch_me(
        client,
        headers,
        {
            "interests": [
                {"categoryId": categories["hiking"], "experienceLevel": "beginner"},
                {"categoryId": categories["camping"], "experienceLevel": "beginner"},
            ]
        },
    )

    response = patch_me(
        client,
        headers,
        {"interests": [{"categoryId": categories["hiking"], "experienceLevel": "advanced"}]},
    )

    assert response.status_code == 200, response.text
    assert [
        (i["categoryName"], i["experienceLevel"]) for i in get_me(client, headers)["interests"]
    ] == [("Hiking", "advanced")]

    assert patch_me(client, headers, {"interests": []}).status_code == 200
    assert get_me(client, headers)["interests"] == []


def test_us04_s1_interests_are_sorted_by_category_name(client, categories):
    headers = signed_in(client)
    body = {
        "interests": [
            {"categoryId": categories[key], "experienceLevel": "beginner"}
            for key in ("trips", "board_games", "hiking")
        ]
    }

    interests = patch_me(client, headers, body).json()["interests"]

    assert [i["categoryName"] for i in interests] == ["Board games", "Hiking", "Trips"]


def test_us04_s2_update_profile_details(client):
    headers = signed_in(client)

    response = patch_me(
        client, headers, {"displayName": "Deniz Y.", "bio": "Hafta sonları doğa yürüyüşü."}
    )

    assert response.status_code == 200, response.text
    # "Then the new values are shown on my profile on web and mobile": both use GET /users/me.
    me = get_me(client, headers)
    assert me["displayName"] == "Deniz Y."
    assert me["bio"] == "Hafta sonları doğa yürüyüşü."
    assert me["bioStatus"] == "visible"
    assert response.json() == me


def test_us04_s2_only_the_sent_fields_change(client, categories):
    headers = signed_in(client)
    patch_me(
        client,
        headers,
        {
            "photoUrl": "https://cdn.example.com/avatars/deniz.jpg",
            "bio": "Bouldering",
            "interests": [{"categoryId": categories["climbing"], "experienceLevel": "beginner"}],
        },
    )

    response = patch_me(client, headers, {"displayName": "Deniz Y."})

    assert response.status_code == 200, response.text
    me = response.json()
    assert me["displayName"] == "Deniz Y."
    assert me["photoUrl"] == "https://cdn.example.com/avatars/deniz.jpg"
    assert me["bio"] == "Bouldering"
    assert [i["categoryName"] for i in me["interests"]] == ["Climbing"]
    assert me["email"] == "deniz@example.com"


def test_us04_s2_photo_and_bio_are_removed_with_null(client):
    headers = signed_in(client)
    patch_me(client, headers, {"photoUrl": "https://cdn.example.com/a.jpg", "bio": "Bouldering"})

    response = patch_me(client, headers, {"photoUrl": None, "bio": None})

    assert response.status_code == 200, response.text
    assert response.json()["photoUrl"] is None
    assert response.json()["bio"] is None
    assert response.json()["bioStatus"] == "visible"


def test_us04_s2_display_name_and_bio_are_trimmed(client):
    headers = signed_in(client)

    me = patch_me(client, headers, {"displayName": "  Deniz Y.  ", "bio": "  Bouldering \n"}).json()

    assert me["displayName"] == "Deniz Y."
    assert me["bio"] == "Bouldering"


def test_us04_s2_blank_bio_is_stored_as_no_bio(client):
    headers = signed_in(client)
    patch_me(client, headers, {"bio": "Bouldering"})

    assert patch_me(client, headers, {"bio": "   "}).json()["bio"] is None


def test_us04_s2_limits_are_inclusive(client):
    headers = signed_in(client)

    response = patch_me(client, headers, {"displayName": "x" * 60, "bio": "y" * 500})

    assert response.status_code == 200, response.text


@pytest.mark.parametrize(
    "body,field",
    [
        ({"displayName": ""}, "displayName"),
        ({"displayName": "   "}, "displayName"),
        ({"displayName": "x" * 61}, "displayName"),
        # Only invisible characters: strip() leaves them, the name would show as blank.
        ({"displayName": "\u200b"}, "displayName"),
        ({"displayName": "\u200c\u200d"}, "displayName"),
        ({"displayName": " \u2060 \ufeff "}, "displayName"),
        ({"displayName": None}, "displayName"),
        ({"bio": "y" * 501}, "bio"),
        ({"photoUrl": "not a url"}, "photoUrl"),
        ({"photoUrl": "javascript:alert(1)"}, "photoUrl"),
        ({"photoUrl": "ftp://cdn.example.com/a.jpg"}, "photoUrl"),
        ({"interests": None}, "interests"),
        ({}, "body"),
        ({"email": "other@example.com"}, "body"),
    ],
)
def test_us04_s2_invalid_details_are_rejected(client, body, field):
    headers = signed_in(client)

    response = patch_me(client, headers, body)

    errors = field_errors(assert_problem(response, 422, "VALIDATION_FAILED"))
    assert field in errors
    me = get_me(client, headers)
    assert me["displayName"] == "Deniz Yılmaz"
    assert me["email"] == "deniz@example.com"


def test_us04_s2_photo_url_length_is_checked_after_percent_encoding(client):
    """1000 × "ü" is 1020 characters as typed but 6020 when stored (%C3%BC each)."""
    headers = signed_in(client)

    response = patch_me(client, headers, {"photoUrl": "https://example.com/" + "ü" * 1000})

    errors = field_errors(assert_problem(response, 422, "VALIDATION_FAILED"))
    assert "photoUrl" in errors
    assert get_me(client, headers)["photoUrl"] is None


@pytest.mark.parametrize("tail,accepted", [(2057, True), (2058, False)])
def test_us04_s2_photo_url_limit_is_inclusive(client, tail, accepted):
    # Stored: "https://example.com/" (20) + "%C3%BC" (6) + tail = 2083 or 2084 characters.
    headers = signed_in(client)

    response = patch_me(client, headers, {"photoUrl": "https://example.com/ü" + "a" * tail})

    if accepted:
        assert response.status_code == 200, response.text
        assert response.json()["photoUrl"] == "https://example.com/%C3%BC" + "a" * tail
    else:
        assert "photoUrl" in field_errors(assert_problem(response, 422, "VALIDATION_FAILED"))


@pytest.mark.parametrize("level", ["expert", "Beginner", "", None, 2])
def test_us04_s3_invalid_experience_level(client, categories, level):
    headers = signed_in(client)
    patch_me(
        client,
        headers,
        {"interests": [{"categoryId": categories["hiking"], "experienceLevel": "beginner"}]},
    )

    response = patch_me(
        client,
        headers,
        {"interests": [{"categoryId": categories["camping"], "experienceLevel": level}]},
    )

    body = assert_problem(response, 422, "VALIDATION_FAILED")
    message = field_errors(body)["interests.0.experienceLevel"]
    assert "beginner" in message and "intermediate" in message and "advanced" in message
    # The change is rejected: the earlier interests are kept.
    assert [i["categoryName"] for i in get_me(client, headers)["interests"]] == ["Hiking"]


def test_us04_s3_same_category_twice(client, categories):
    headers = signed_in(client)

    response = patch_me(
        client,
        headers,
        {
            "interests": [
                {"categoryId": categories["hiking"], "experienceLevel": "beginner"},
                {"categoryId": categories["hiking"], "experienceLevel": "advanced"},
            ]
        },
    )

    body = assert_problem(response, 422, "VALIDATION_FAILED")
    assert "only once" in field_errors(body)["interests"]
    assert get_me(client, headers)["interests"] == []


def test_us04_s3_unknown_category(client, categories):
    headers = signed_in(client)

    response = patch_me(
        client,
        headers,
        {
            "interests": [
                {"categoryId": categories["hiking"], "experienceLevel": "beginner"},
                {"categoryId": str(uuid.uuid4()), "experienceLevel": "beginner"},
            ],
            "displayName": "Deniz Y.",
        },
    )

    body = assert_problem(response, 422, "VALIDATION_FAILED")
    assert field_errors(body) == {"interests.1.categoryId": "Unknown category."}
    # Nothing of the request is saved, not even the valid fields.
    me = get_me(client, headers)
    assert me["interests"] == []
    assert me["displayName"] == "Deniz Yılmaz"


def test_us04_s3_category_id_must_be_a_uuid(client):
    headers = signed_in(client)

    response = patch_me(
        client, headers, {"interests": [{"categoryId": "hiking", "experienceLevel": "beginner"}]}
    )

    body = assert_problem(response, 422, "VALIDATION_FAILED")
    assert "interests.0.categoryId" in field_errors(body)


def test_us04_at_most_20_interests(client, categories):
    headers = signed_in(client)
    interests = [{"categoryId": categories["hiking"], "experienceLevel": "beginner"}] * 21

    response = patch_me(client, headers, {"interests": interests})

    assert "interests" in field_errors(assert_problem(response, 422, "VALIDATION_FAILED"))


def test_us04_editing_requires_sign_in(client):
    response = client.patch(f"{API}/users/me", json={"displayName": "Deniz Y."})

    assert_problem(response, 401, "UNAUTHENTICATED")
