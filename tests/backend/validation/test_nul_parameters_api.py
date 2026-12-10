"""NUL characters in path and query parameters (#109).

#88 refuses NUL in request bodies (CamelModel); path and query parameters are not bodies, so a
NUL in them reached the database: SQLite (these tests) accepted it, PostgreSQL refused it and the
API answered 500. Now one dependency of the app (`reject_nul_in_parameters`, added in create_app)
refuses a NUL in the decoded value of any path or query parameter of any route with the 422 of
#88. test_nul_characters_postgres.py sends the same requests to PostgreSQL.
"""

from urllib.parse import unquote

import anyio
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app

from ..moderation_panel import conftest as panel_fixtures
from .conftest import (
    API,
    CLUBS,
    ENCODINGS,
    LISTINGS,
    NUL_PARAMETER_REQUESTS,
    PUSH_TOKENS,
    QUEUE,
    assert_nul_refused,
    assert_problem,
    new_listing,
    nul_error,
    nul_in_every_get_route,
)

# App, database, clock, categories and keyword moderation (autouse), users, a moderator.
client = panel_fixtures.client
clock = panel_fixtures.clock
session_factory = panel_fixtures.session_factory
seed_categories = panel_fixtures.seed_categories
keyword_moderation = panel_fixtures.keyword_moderation
people = panel_fixtures.people
moderator = panel_fixtures.moderator


@pytest.mark.parametrize(("send", "field"), NUL_PARAMETER_REQUESTS)
def test_parameter_with_nul_is_refused_with_422(client, people, moderator, send, field):
    assert_nul_refused(send(client, people, moderator), field)


def test_nul_in_a_query_parameter_of_every_get_route_is_refused(client, moderator):
    """Every GET route, each of its query parameters and one it does not declare: never a 500,
    always the NUL error of that parameter. New routes are covered without changing the test."""
    assert nul_in_every_get_route(client, moderator) == []


def test_new_routes_are_covered_automatically():
    """`reject_nul_in_parameters` is installed on the FastAPI app itself, so any route added later
    inherits it without per-route wiring."""
    from app.api.deps import reject_nul_in_parameters

    application = create_app()
    assert application.router.dependencies
    assert application.router.dependencies[0].dependency is reject_nul_in_parameters

    @application.get("/_probe/{item_id}")
    def probe(item_id: str, tag: str | None = None) -> dict[str, str | None]:
        return {"itemId": item_id, "tag": tag}

    with TestClient(application) as test_client:
        assert_nul_refused(test_client.get("/_probe/a%00b"), "itemId")
        assert_nul_refused(test_client.get("/_probe/ok?tag=a%00b"), "tag")
        ok = test_client.get("/_probe/ok?tag=clean")
        assert ok.status_code == 200 and ok.json() == {"itemId": "ok", "tag": "clean"}


def test_every_parameter_with_nul_is_listed(client, moderator):
    response = client.get(f"{CLUBS}?pageSize=%00&page=1&q=a%00b&q=%00", headers=moderator)

    body = assert_problem(response, 422, "VALIDATION_FAILED")
    assert body["errors"] == [nul_error("pageSize"), nul_error("q")]


def test_nul_in_path_and_query_together_lists_both(client, moderator):
    response = client.get(f"{LISTINGS}/%00?q=%00", headers=moderator)

    body = assert_problem(response, 422, "VALIDATION_FAILED")
    assert body["errors"] == [nul_error("listingId"), nul_error("q")]


def test_path_parameter_is_named_in_camel_case(client, moderator):
    # `listing_id` in the code; the API uses camelCase names everywhere.
    assert_nul_refused(client.get(f"{LISTINGS}/%00", headers=moderator), "listingId")


def test_nul_in_the_name_of_a_query_parameter_is_refused(client):
    assert_nul_refused(client.get(f"{CLUBS}?a%00b=1"), "a\x00b")


def test_nameless_query_parameter_with_nul_uses_query_as_field(client):
    assert_nul_refused(client.get(f"{CLUBS}?=%00"), "query")


def test_unknown_path_and_wrong_method_are_answered_as_before(client):
    """The check runs after the route is found."""
    assert_problem(client.get(f"{API}/nothing-here%00"), 404, "NOT_FOUND")
    assert_problem(client.put(f"{CLUBS}?q=%00"), 405, "METHOD_NOT_ALLOWED")


def test_check_runs_before_the_session_check(client):
    """The request is malformed whoever sends it: 422 also without a session, and nothing is read
    from the database (the other dependencies, such as the session, run after it)."""
    response = client.delete(f"{PUSH_TOKENS}/ExponentPushToken%5Bab%00cd%5D")

    assert_nul_refused(response, "pushToken")


# ───────── values without NUL are not affected ─────────


@pytest.mark.parametrize("value", ENCODINGS)
def test_query_values_without_nul_are_accepted(client, moderator, value):
    for url in (f"{CLUBS}?q={value}", f"{LISTINGS}?q={value}", f"{QUEUE}?kind={value}"):
        response = client.get(url, headers=moderator)
        assert response.status_code == 200, f"{url}: {response.text}"


def test_text_percent_00_is_searched_as_text(client, people):
    """`%2500` is the text "%00", not a NUL: the search finds it."""
    organizer = people.add("Ece")
    new_listing(client, organizer, title="Kamp %00 indirimli")
    new_listing(client, organizer, title="Kamp")

    response = client.get(f"{LISTINGS}?q=%2500")

    assert response.status_code == 200, response.text
    assert [item["title"] for item in response.json()["items"]] == ["Kamp %00 indirimli"]


def _asgi_delete(app, raw_path: str, headers: dict[str, str]) -> int:
    """Sends DELETE directly to the ASGI app with `path` decoded once, like uvicorn.

    Starlette's TestClient decodes the path twice (`%2500` becomes NUL), so a path containing the
    literal text "%00" cannot be sent through TestClient without looking like a NUL.
    """
    status_code = 0

    async def call() -> None:
        nonlocal status_code
        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "DELETE",
            "scheme": "http",
            "path": unquote(raw_path),
            "raw_path": raw_path.encode("ascii"),
            "root_path": "",
            "query_string": b"",
            "headers": [
                (name.lower().encode("ascii"), value.encode("ascii"))
                for name, value in headers.items()
            ],
            "client": ("127.0.0.1", 0),
            "server": ("testserver", 80),
        }

        async def receive() -> dict[str, object]:
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message: dict[str, object]) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message["status"])

        await app(scope, receive, send)

    anyio.run(call)
    return status_code


def test_push_token_with_text_percent_00_is_deleted(client, people, session_factory):
    headers = people.add("Ece")
    token = "ExponentPushToken[ab%00cd]"
    registered = client.post(PUSH_TOKENS, json={"token": token, "platform": "ios"}, headers=headers)
    assert registered.status_code == 204, registered.text

    status_code = _asgi_delete(
        client.app, f"{PUSH_TOKENS}/ExponentPushToken%5Bab%2500cd%5D", headers
    )

    assert status_code == 204
    with session_factory() as db:
        assert db.execute(text("SELECT COUNT(*) FROM push_tokens")).scalar_one() == 0
