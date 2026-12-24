"""US-06 (FR-06.1) ile US-04/US-05 (#25): hesap silmede profil verileri ve herkese açık profil."""

import uuid

from sqlalchemy import select, text

from app.models.category import category_id_for
from app.models.moderation import ModerationCaseRecord
from app.models.user import BioStatus, User
from app.recommendations import DEFAULT_CATEGORIES
from app.services.profile_service import ACCOUNT_DELETED_REASON

from ..auth.conftest import API, PASSWORD, assert_problem
from ..listings.conftest import sign_up

ME = f"{API}/users/me"


def delete_account(client, headers):
    return client.request("DELETE", ME, json={"password": PASSWORD}, headers=headers)


def with_profile(client, email: str) -> tuple[dict[str, str], str]:
    """Fotoğrafı, bio'su ve iki ilgi alanı olan bir kullanıcı açar: (başlık, kimlik)."""
    headers = sign_up(client, email)
    response = client.patch(
        ME,
        json={
            "photoUrl": "https://example.com/deniz.jpg",
            "bio": "Hafta sonları yürüyüş ve kutu oyunları.",
            "interests": [
                {"categoryId": str(category_id_for("hiking")), "experienceLevel": "advanced"},
                {"categoryId": str(category_id_for("board_games")), "experienceLevel": "beginner"},
            ],
        },
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert len(response.json()["interests"]) == 2
    return headers, response.json()["id"]


def interest_count(session_factory, user_id: str) -> int:
    with session_factory() as db:
        return db.execute(
            text("SELECT COUNT(*) FROM user_interests WHERE user_id = :id"),
            {"id": uuid.UUID(user_id).hex},
        ).scalar_one()


def test_fr06_profile_data_is_deleted(client, clock, session_factory):
    headers, user_id = with_profile(client, "deniz@example.com")
    _, other_id = with_profile(client, "mert@example.com")
    assert interest_count(session_factory, user_id) == 2

    assert delete_account(client, headers).status_code == 204

    with session_factory() as db:
        user = db.get(User, uuid.UUID(user_id))
        assert user.photo_url is None
        assert user.bio is None
        assert user.bio_status is BioStatus.VISIBLE
        assert user.interests == []
        categories = db.execute(text("SELECT COUNT(*) FROM categories")).scalar_one()
    assert interest_count(session_factory, user_id) == 0
    # Kategoriler ve başka kullanıcıların ilgi alanları silinmez.
    assert categories == len(DEFAULT_CATEGORIES)
    assert interest_count(session_factory, other_id) == 2


def test_fr06_open_bio_case_is_closed(client, clock, session_factory):
    """Silinen bio için kuyrukta incelenecek bir şey kalmaz; bu bir moderatör kararı değildir."""
    headers = sign_up(client, "deniz@example.com")
    response = client.patch(ME, json={"bio": "Salak olan yazmasın."}, headers=headers)
    assert response.json()["bioStatus"] == "under_review"

    assert delete_account(client, headers).status_code == 204

    with session_factory() as db:
        [case] = db.scalars(
            select(ModerationCaseRecord).where(ModerationCaseRecord.content_type == "bio")
        ).all()
    assert case.status == "resolved"
    assert (case.decision, case.decided_by_id) == (None, None)
    assert case.decision_reason == ACCOUNT_DELETED_REASON


def test_fr06_deleted_account_has_no_public_profile(client, clock):
    headers, user_id = with_profile(client, "deniz@example.com")
    viewer = sign_up(client, "mert@example.com")
    assert client.get(f"{API}/users/{user_id}", headers=viewer).status_code == 200

    assert delete_account(client, headers).status_code == 204

    assert_problem(client.get(f"{API}/users/{user_id}", headers=viewer), 404, "NOT_FOUND")
