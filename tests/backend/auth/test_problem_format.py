"""Common application/problem+json error format (RFC 9457) for every error response."""

from fastapi import APIRouter

from .conftest import API, assert_problem


def test_fastapi_validation_error_is_a_problem(client):
    response = client.post(f"{API}/auth/register", json={"name": "Deniz"})

    body = assert_problem(response, 422, "VALIDATION_FAILED")
    fields = {error["field"] for error in body["errors"]}
    # Locations are given without the "body" prefix.
    assert {"email", "password", "isAdult", "privacyNoticeAccepted"} <= fields
    for error in body["errors"]:
        assert error["message"] and error["code"]


def test_malformed_json_is_a_problem(client):
    response = client.post(
        f"{API}/auth/login",
        content=b"{not json",
        headers={"Content-Type": "application/json"},
    )

    assert_problem(response, 422, "VALIDATION_FAILED")


def test_unknown_route_is_a_problem(client):
    assert_problem(client.get(f"{API}/does-not-exist"), 404, "NOT_FOUND")


def test_wrong_method_is_a_problem(client):
    assert_problem(client.get(f"{API}/auth/login"), 405, "METHOD_NOT_ALLOWED")


def test_unexpected_error_is_a_problem_without_details(client):
    router = APIRouter()

    @router.get("/test-only/boom")
    def boom():
        raise RuntimeError("secret internal detail")

    client.app.include_router(router)

    response = client.get("/test-only/boom")

    assert_problem(response, 500, "INTERNAL_ERROR")
    assert "secret internal detail" not in response.text
