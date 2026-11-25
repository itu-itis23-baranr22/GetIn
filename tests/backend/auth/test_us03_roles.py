"""US-03 — Role-based access (FR-03, NFR-02)."""

import pytest
from fastapi import APIRouter, Depends
from sqlalchemy import text

from .conftest import API, assert_problem, auth_header, register

MODERATOR_ONLY = "/test-only/moderation"


@pytest.fixture
def moderator_route(client):
    """Stand-in for the moderation dashboard (#52) guarded by `require_role`."""
    from app.api.deps import require_role
    from app.models.user import UserRole

    router = APIRouter()

    @router.get(MODERATOR_ONLY, dependencies=[Depends(require_role(UserRole.MODERATOR))])
    def dashboard():
        return {"ok": True}

    client.app.include_router(router)
    return MODERATOR_ONLY


def make_moderator(session_factory, email):
    with session_factory() as db:
        db.execute(text("UPDATE users SET role = 'moderator' WHERE email = :e"), {"e": email})
        db.commit()


# US-03-S1 (başkasının ilanını düzenleme): ilan uç noktalarıyla birlikte
# tests/backend/listings/test_us10_edit.py ve test_us11_cancel.py içinde test edilir.


def test_us03_s2_moderator_only_function_is_refused_for_participants(client, moderator_route):
    token = register(client).json()["accessToken"]

    response = client.get(moderator_route, headers=auth_header(token))

    assert_problem(response, 403, "FORBIDDEN")


def test_us03_s2_moderator_only_function_is_allowed_for_moderators(
    client, session_factory, moderator_route
):
    token = register(client).json()["accessToken"]
    make_moderator(session_factory, "deniz@example.com")

    response = client.get(moderator_route, headers=auth_header(token))

    assert response.status_code == 200
    # The role is read from the database on every request, not from the token.
    assert client.get(f"{API}/users/me", headers=auth_header(token)).json()["isModerator"] is True


def test_us03_s3_not_signed_in(client):
    response = client.get(f"{API}/users/me")

    assert_problem(response, 401, "UNAUTHENTICATED")
    assert response.headers["www-authenticate"] == "Bearer"


def test_us03_s3_not_signed_in_on_a_role_protected_function(client, moderator_route):
    assert_problem(client.get(moderator_route), 401, "UNAUTHENTICATED")


@pytest.mark.parametrize("token", ["garbage", "a.b.c"])
def test_us03_s3_invalid_token_is_refused(client, token):
    response = client.get(f"{API}/users/me", headers=auth_header(token))

    assert_problem(response, 401, "UNAUTHENTICATED")
