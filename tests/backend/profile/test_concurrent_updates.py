"""A profile edit or account deletion that overlaps with another change to the same user
(FR-06.1, FR-45.1).

The AI check of a bio can take seconds, so update_profile runs it without a lock, then locks and
refreshes the user row before writing. Account deletion does the same after its password check
(bcrypt). SQLite has no row locks: these tests put the other change inside the moderation call
or the password check, which is the window the lock and the refresh close. The kind of lock is
checked on the SQL compiled for PostgreSQL; tests/backend/account/test_user_row_lock_postgres.py
runs the same races on a real PostgreSQL database.
"""

import re
import uuid

import pytest
from sqlalchemy import event
from sqlalchemy.dialects import postgresql

from app.models.category import category_id_for
from app.models.user import BioStatus, ExperienceLevel, User, UserInterest
from app.services import account_service

from ..auth.conftest import PASSWORD
from .conftest import API, FLAGGED_BIO, assert_problem, get_me, patch_me, signed_in

ME = f"{API}/users/me"
SAFE_BIO = "Hafta sonları doğa yürüyüşü."
# The row lock clause that ends a locking SELECT on PostgreSQL.
LOCK_CLAUSE = re.compile(r"FOR (?:NO KEY UPDATE|UPDATE|KEY SHARE|SHARE)(?: OF [\w, ]+)?$")


@pytest.fixture
def row_locks(session_factory):
    """The row locks of the SELECTs that run in the test sessions, e.g. "FOR UPDATE OF users".
    SQLite leaves the lock out of its SQL, so each SELECT is compiled for PostgreSQL."""
    locks: list[str] = []

    def record(state) -> None:
        if state.is_select:
            sql = str(state.statement.compile(dialect=postgresql.dialect()))
            if match := LOCK_CLAUSE.search(sql):
                locks.append(match.group())

    event.listen(session_factory, "do_orm_execute", record)
    yield locks
    event.remove(session_factory, "do_orm_execute", record)


@pytest.fixture
def during_moderation(moderation, monkeypatch):
    """`during_moderation(action)`: the next AI check runs `action` first, as if another request
    finished while this one waited for the AI service."""

    def install(action) -> None:
        classify = moderation.classifier.classify
        pending = [action]

        def classify_after_action(text: str):
            while pending:
                pending.pop()()
            return classify(text)

        monkeypatch.setattr(moderation.classifier, "classify", classify_after_action)

    return install


@pytest.fixture
def during_password_check(monkeypatch):
    """`during_password_check(action)`: the next account deletion runs `action` while it checks
    the password, as if another request finished meanwhile."""

    def install(action) -> None:
        verify = account_service.verify_password
        pending = [action]

        def verify_after_action(password: str, password_hash: str) -> bool:
            while pending:
                pending.pop()()
            return verify(password, password_hash)

        monkeypatch.setattr(account_service, "verify_password", verify_after_action)

    return install


def delete_account(client, headers):
    return client.request("DELETE", ME, json={"password": PASSWORD}, headers=headers)


def stored_user(session_factory, user_id: str) -> User:
    with session_factory() as db:
        return db.get(User, uuid.UUID(user_id))


def set_bio_status(session_factory, user_id: str, status: BioStatus) -> None:
    """What a moderator's restore does to the user row (services/moderation_admin.py)."""
    with session_factory() as db:
        db.get(User, uuid.UUID(user_id)).bio_status = status
        db.commit()


def notification_types(client, headers) -> list[str]:
    response = client.get(f"{API}/notifications", headers=headers)
    assert response.status_code == 200, response.text
    return [notice["type"] for notice in response.json()["items"]]


def test_account_deleted_during_moderation_gets_no_profile_data(
    client, session_factory, moderation, during_moderation
):
    headers = signed_in(client)
    user_id = get_me(client, headers)["id"]
    deletions = []
    during_moderation(lambda: deletions.append(delete_account(client, headers)))

    response = patch_me(
        client,
        headers,
        {
            "displayName": "Yeni Ad",
            "photoUrl": "https://example.com/new.jpg",
            "bio": FLAGGED_BIO,
            "interests": [
                {"categoryId": str(category_id_for("hiking")), "experienceLevel": "advanced"}
            ],
        },
    )

    assert [deletion.status_code for deletion in deletions] == [204]
    assert_problem(response, 401, "UNAUTHENTICATED")
    user = stored_user(session_factory, user_id)
    assert user.is_deleted
    assert user.display_name == "Deleted user"
    assert (user.photo_url, user.bio, user.interests) == (None, None, [])
    # The flagged bio's queue entry was part of the same transaction and went with it.
    assert moderation.cases() == []


def test_flagged_bio_stays_under_review_when_the_old_one_is_restored_meanwhile(
    client, session_factory, during_moderation
):
    headers = signed_in(client)
    user_id = get_me(client, headers)["id"]
    patch_me(client, headers, {"bio": FLAGGED_BIO})
    during_moderation(lambda: set_bio_status(session_factory, user_id, BioStatus.VISIBLE))

    response = patch_me(client, headers, {"bio": f"{FLAGGED_BIO} (yeni)"})

    assert response.status_code == 200, response.text
    assert response.json()["bioStatus"] == "under_review"
    assert stored_user(session_factory, user_id).bio_status is BioStatus.UNDER_REVIEW
    viewer = signed_in(client, name="Mert Can", email="mert@example.com")
    assert client.get(f"{API}/users/{user_id}", headers=viewer).json()["bio"] is None
    # The bio was visible again before this edit, so it goes under review again (FR-45.1).
    assert notification_types(client, headers).count("content_under_review") == 2


def test_clean_bio_is_visible_when_the_old_one_is_restored_meanwhile(
    client, session_factory, during_moderation
):
    """The status is decided on the refreshed row: the restored bio is no longer under review,
    so a clean edit is not kept under review."""
    headers = signed_in(client)
    user_id = get_me(client, headers)["id"]
    patch_me(client, headers, {"bio": FLAGGED_BIO})
    during_moderation(lambda: set_bio_status(session_factory, user_id, BioStatus.VISIBLE))

    response = patch_me(client, headers, {"bio": SAFE_BIO})

    assert response.status_code == 200, response.text
    assert response.json()["bioStatus"] == "visible"
    user = stored_user(session_factory, user_id)
    assert (user.bio, user.bio_status) == (SAFE_BIO, BioStatus.VISIBLE)


def test_interest_added_meanwhile_is_updated_not_inserted_twice(
    client, session_factory, during_moderation
):
    headers = signed_in(client)
    user_id = get_me(client, headers)["id"]
    hiking = category_id_for("hiking")

    def add_hiking() -> None:
        with session_factory() as db:
            db.add(
                UserInterest(
                    user_id=uuid.UUID(user_id),
                    category_id=hiking,
                    experience_level=ExperienceLevel.ADVANCED,
                )
            )
            db.commit()

    during_moderation(add_hiking)

    response = patch_me(
        client,
        headers,
        {
            "bio": SAFE_BIO,
            "interests": [{"categoryId": str(hiking), "experienceLevel": "beginner"}],
        },
    )

    assert response.status_code == 200, response.text
    assert [
        (interest["categoryId"], interest["experienceLevel"])
        for interest in response.json()["interests"]
    ] == [(str(hiking), "beginner")]


def test_profile_edit_during_account_deletion_is_deleted_too(
    client, session_factory, during_password_check
):
    """The reverse order of the first test: the deletion starts first and a profile edit is
    saved while it checks the password."""
    headers = signed_in(client)
    user_id = get_me(client, headers)["id"]
    edits = []
    during_password_check(
        lambda: edits.append(
            patch_me(
                client,
                headers,
                {
                    "photoUrl": "https://example.com/late.jpg",
                    "bio": SAFE_BIO,
                    "interests": [
                        {
                            "categoryId": str(category_id_for("hiking")),
                            "experienceLevel": "advanced",
                        }
                    ],
                },
            )
        )
    )

    response = delete_account(client, headers)

    assert [edit.status_code for edit in edits] == [200]
    assert response.status_code == 204, response.text
    user = stored_user(session_factory, user_id)
    assert user.is_deleted
    assert (user.photo_url, user.bio, user.bio_status, user.interests) == (
        None,
        None,
        BioStatus.VISIBLE,
        [],
    )


def test_second_deletion_of_the_same_account_gets_401(client, during_password_check):
    headers = signed_in(client)
    deletions = []
    during_password_check(lambda: deletions.append(delete_account(client, headers)))

    response = delete_account(client, headers)

    assert [deletion.status_code for deletion in deletions] == [204]
    assert_problem(response, 401, "UNAUTHENTICATED")


def test_profile_edit_locks_the_user_row_for_no_key_update(client, row_locks):
    """FOR NO KEY UPDATE, not FOR UPDATE (#83 review): an account deletion or another edit of
    the same user waits, the foreign key checks (FOR KEY SHARE) of transactions that write a
    notification for this user do not."""
    headers = signed_in(client)
    row_locks.clear()

    response = patch_me(client, headers, {"bio": SAFE_BIO})

    assert response.status_code == 200, response.text
    assert row_locks == ["FOR NO KEY UPDATE OF users"]


def test_account_deletion_locks_the_user_row_for_no_key_update(client, row_locks):
    """With FOR UPDATE, deleting an approved participant's account and the organizer's board post
    on the same listing deadlocked on PostgreSQL (#83 review)."""
    headers = signed_in(client)
    row_locks.clear()

    response = delete_account(client, headers)

    assert response.status_code == 204, response.text
    assert row_locks == ["FOR NO KEY UPDATE OF users"]
