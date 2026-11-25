"""A saved bio is checked by the content moderation (FR-44, FR-45; UC-02 E2, UC-17)."""

from app.moderation import ContentType

from .conftest import API, FLAGGED_BIO, get_me, patch_me, signed_in


def my_id(client, headers) -> str:
    return get_me(client, headers)["id"]


def test_flagged_bio_is_under_review_and_queued(client, moderation):
    headers = signed_in(client)

    response = patch_me(client, headers, {"bio": FLAGGED_BIO})

    assert response.status_code == 200, response.text
    # The author still sees the bio, with its status (FR-45: the author is informed).
    assert response.json()["bio"] == FLAGGED_BIO
    assert response.json()["bioStatus"] == "under_review"
    [case] = moderation.queue.open_cases()
    assert case.content_type is ContentType.BIO
    assert case.content_id == my_id(client, headers)


def test_flagged_bio_is_hidden_from_other_users(client):
    author = signed_in(client, name="Ece Kaya", email="ece@example.com")
    patch_me(client, author, {"bio": FLAGGED_BIO})

    profile = client.get(f"{API}/users/{my_id(client, author)}", headers=signed_in(client)).json()

    assert profile["bio"] is None


def test_safe_bio_is_visible(client, moderation):
    headers = signed_in(client)

    response = patch_me(client, headers, {"bio": "Hafta sonları doğa yürüyüşü."})

    assert response.json()["bioStatus"] == "visible"
    assert moderation.queue.open_cases() == []


def test_only_the_bio_text_is_sent_to_the_ai_service(client, moderation):
    headers = signed_in(client)

    patch_me(client, headers, {"displayName": "Deniz Y.", "bio": "Bouldering"})

    # NFR-05.3: no name, email address or id goes to the AI service.
    assert moderation.classifier.calls == ["Bouldering"]


def test_editing_a_flagged_bio_checks_it_again(client, moderation):
    headers = signed_in(client)
    patch_me(client, headers, {"bio": FLAGGED_BIO})

    response = patch_me(client, headers, {"bio": "Hafta sonları doğa yürüyüşü."})

    assert response.json()["bioStatus"] == "visible"
    assert moderation.classifier.calls == [FLAGGED_BIO, "Hafta sonları doğa yürüyüşü."]


def test_unchanged_bio_is_not_checked_again(client, moderation):
    headers = signed_in(client)
    patch_me(client, headers, {"bio": FLAGGED_BIO})

    response = patch_me(client, headers, {"bio": FLAGGED_BIO, "displayName": "Deniz Y."})

    # Sending the same text does not lift the review.
    assert response.json()["bioStatus"] == "under_review"
    assert moderation.classifier.calls == [FLAGGED_BIO]


def test_other_fields_do_not_touch_the_bio_status(client, moderation, categories):
    headers = signed_in(client)
    patch_me(client, headers, {"bio": FLAGGED_BIO})

    response = patch_me(
        client,
        headers,
        {
            "displayName": "Deniz Y.",
            "interests": [{"categoryId": categories["hiking"], "experienceLevel": "beginner"}],
        },
    )

    assert response.json()["bioStatus"] == "under_review"
    assert moderation.classifier.calls == [FLAGGED_BIO]


def test_removing_the_bio_needs_no_check(client, moderation):
    headers = signed_in(client)
    patch_me(client, headers, {"bio": FLAGGED_BIO})

    response = patch_me(client, headers, {"bio": None})

    assert response.json()["bio"] is None
    assert response.json()["bioStatus"] == "visible"
    assert moderation.classifier.calls == [FLAGGED_BIO]


def test_rejected_request_is_not_sent_to_moderation(client, moderation):
    headers = signed_in(client)

    response = patch_me(client, headers, {"bio": "Bouldering", "displayName": ""})

    assert response.status_code == 422
    assert moderation.classifier.calls == []
