"""A saved bio is checked by the content moderation (FR-44, FR-45; UC-02 E2, UC-17).

Flagged bios go to the database queue (#51) and the author is notified (#42). The moderator's
decision on a bio is tested in tests/backend/moderation_panel/test_bio_decisions.py.
"""

import uuid

from app.services.profile_service import BIO_DELETED_REASON

from .conftest import API, FLAGGED_BIO, get_me, patch_me, signed_in

SAFE_BIO = "Hafta sonları doğa yürüyüşü."


def my_id(client, headers) -> str:
    return get_me(client, headers)["id"]


def notifications(client, headers) -> list[dict]:
    response = client.get(f"{API}/notifications", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["items"]


def test_flagged_bio_is_under_review_and_queued(client, moderation):
    headers = signed_in(client)

    response = patch_me(client, headers, {"bio": FLAGGED_BIO})

    assert response.status_code == 200, response.text
    # The author still sees the bio, with its status (FR-45: the author is informed).
    assert response.json()["bio"] == FLAGGED_BIO
    assert response.json()["bioStatus"] == "under_review"
    [case] = moderation.cases()
    assert (case.kind, case.content_type) == ("flagged_content", "bio")
    assert case.content_id == uuid.UUID(my_id(client, headers))
    assert (case.reason, case.source) == ("spam", "gemini")


def test_author_is_notified_when_the_bio_goes_under_review(client):
    headers = signed_in(client)

    patch_me(client, headers, {"bio": FLAGGED_BIO})

    [notice] = notifications(client, headers)
    assert notice["type"] == "content_under_review"
    assert notice["title"] == "Your bio is under review"
    assert "hidden from other users" in notice["body"]


def test_flagged_bio_is_hidden_from_other_users(client):
    author = signed_in(client, name="Ece Kaya", email="ece@example.com")
    patch_me(client, author, {"bio": FLAGGED_BIO})

    profile = client.get(f"{API}/users/{my_id(client, author)}", headers=signed_in(client)).json()

    assert profile["bio"] is None


def test_safe_bio_is_visible(client, moderation):
    headers = signed_in(client)

    response = patch_me(client, headers, {"bio": SAFE_BIO})

    assert response.json()["bioStatus"] == "visible"
    assert moderation.cases() == []
    assert notifications(client, headers) == []


def test_only_the_bio_text_is_sent_to_the_ai_service(client, moderation):
    headers = signed_in(client)

    patch_me(client, headers, {"displayName": "Deniz Y.", "bio": "Bouldering"})

    # NFR-05.3: no name, email address or id goes to the AI service.
    assert moderation.classifier.calls == ["Bouldering"]


def test_editing_a_bio_under_review_keeps_it_under_review(client, moderation):
    """As with listings, only the moderator's decision ends the review."""
    headers = signed_in(client)
    patch_me(client, headers, {"bio": FLAGGED_BIO})

    response = patch_me(client, headers, {"bio": SAFE_BIO})

    assert response.json()["bio"] == SAFE_BIO
    assert response.json()["bioStatus"] == "under_review"
    # The new text is checked too; the open case stays, and the author is not notified again.
    assert moderation.classifier.calls == [FLAGGED_BIO, SAFE_BIO]
    assert len(moderation.cases()) == 1
    assert len(notifications(client, headers)) == 1


def test_flagging_again_under_review_keeps_one_case_and_one_notice(client, moderation):
    headers = signed_in(client)
    patch_me(client, headers, {"bio": FLAGGED_BIO})

    patch_me(client, headers, {"bio": f"{FLAGGED_BIO}!"})

    assert len(moderation.cases()) == 1
    assert len(notifications(client, headers)) == 1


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


def test_deleting_a_bio_under_review_closes_its_case(client, moderation):
    headers = signed_in(client)
    patch_me(client, headers, {"bio": FLAGGED_BIO})

    response = patch_me(client, headers, {"bio": None})

    assert response.json()["bio"] is None
    assert response.json()["bioStatus"] == "visible"
    assert moderation.classifier.calls == [FLAGGED_BIO]
    # Nothing is left to review. Not a moderator decision: no decision, no moderator.
    assert moderation.cases() == []
    [case] = moderation.cases("resolved")
    assert (case.decision, case.decided_by_id) == (None, None)
    assert case.decision_reason == BIO_DELETED_REASON


def test_rejected_request_is_not_sent_to_moderation(client, moderation):
    headers = signed_in(client)

    response = patch_me(client, headers, {"bio": "Bouldering", "displayName": ""})

    assert response.status_code == 422
    assert moderation.classifier.calls == []
    assert moderation.cases() == []
