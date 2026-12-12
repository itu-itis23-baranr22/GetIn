"""Requests with a NUL character in a text field (#88) or in a path or query parameter (#109),
shared by the SQLite and the PostgreSQL tests. Each sender creates what its request needs (users,
a listing) and returns the response. There are no fixtures here: each test module takes the ones
it needs.
"""

import re

import pytest

from ..auth.conftest import API, assert_problem, register
from ..listings.conftest import BELGRAD, LISTINGS, listing_body
from ..participation.conftest import new_listing

NUL_MESSAGE = "Text must not contain NUL characters."
CLUBS = f"{API}/clubs"
QUEUE = f"{API}/moderation/queue"
PUSH_TOKENS = f"{API}/users/me/push-tokens"


def assert_nul_refused(response, field: str) -> None:
    """422 in the usual problem+json format, with only the NUL error of `field` (camelCase)."""
    body = assert_problem(response, 422, "VALIDATION_FAILED")
    assert body["errors"] == [nul_error(field)]


def nul_error(field: str) -> dict[str, str]:
    return {"field": field, "code": "value_error", "message": NUL_MESSAGE}


def register_name(client, people):
    # The display name is called `name` in the register request (API contract).
    return register(client, name="Deniz\x00 Yılmaz")


def profile_display_name(client, people):
    return client.patch(
        f"{API}/users/me", json={"displayName": "Ece\x00 Kaya"}, headers=people.add("Ece")
    )


def profile_bio(client, people):
    return client.patch(
        f"{API}/users/me", json={"bio": "Doğa\x00 yürüyüşü severim."}, headers=people.add("Ece")
    )


def listing_title(client, people):
    body = listing_body(title="Sabah\x00 yürüyüşü")
    return client.post(LISTINGS, json=body, headers=people.add("Ece"))


def listing_description(client, people):
    body = listing_body(description="Kolay tempolu\x00 yürüyüş.")
    return client.post(LISTINGS, json=body, headers=people.add("Ece"))


def listing_address(client, people):
    body = listing_body(location={**BELGRAD, "address": "Neşet Suyu\x00 girişi"})
    return client.post(LISTINGS, json=body, headers=people.add("Ece"))


def board_message(client, people):
    organizer = people.add("Ece")
    listing = new_listing(client, organizer)
    return client.post(
        f"{LISTINGS}/{listing['id']}/messages",
        json={"body": "Otoparkta\x00 buluşalım."},
        headers=organizer,
    )


def _report(**fields):
    def send(client, people):
        listing = new_listing(client, people.add("Ece"))
        body = {"targetType": "listing", "targetId": listing["id"], "reason": "spam", **fields}
        return client.post(f"{API}/reports", json=body, headers=people.add("Ali"))

    return send


# (sender, field in the error). `reason` is a choice, not free text: it was already refused, but
# with "Input should be ..."; `comment` is the free text of a report.
NUL_REQUESTS = [
    pytest.param(register_name, "name", id="register-name"),
    pytest.param(profile_display_name, "displayName", id="profile-displayName"),
    pytest.param(profile_bio, "bio", id="profile-bio"),
    pytest.param(listing_title, "title", id="listing-title"),
    pytest.param(listing_description, "description", id="listing-description"),
    pytest.param(listing_address, "location.address", id="listing-location.address"),
    pytest.param(board_message, "body", id="message-body"),
    pytest.param(_report(reason="spam\x00"), "reason", id="report-reason"),
    pytest.param(_report(comment="Sahte\x00 ilan."), "comment", id="report-comment"),
]


# ───────── #109: path and query parameters ─────────
# Senders take (client, people, moderator). The NUL is written as %00 in the URL or sent in
# `params`, which httpx writes as %00 as well.


def push_token(client, people, moderator):
    """The path parameter of DELETE /users/me/push-tokens/{pushToken} (`push_token` in the code)."""
    headers = people.add("Ece")
    registered = client.post(
        PUSH_TOKENS,
        json={"token": "ExponentPushToken[abcd]", "platform": "android"},
        headers=headers,
    )
    assert registered.status_code == 204, registered.text
    return client.delete(f"{PUSH_TOKENS}/ExponentPushToken%5Bab%00cd%5D", headers=headers)


def moderation_kind(client, people, moderator):
    """`kind` can be repeated; here the second value has the NUL."""
    return client.get(f"{QUEUE}?kind=report&kind=club%00_request", headers=moderator)


def club_search(client, people, moderator):
    return client.get(CLUBS, params={"q": "Dağ\x00cılık"}, headers=people.add("Ece"))


def listing_search(client, people, moderator):
    """`q` of GET /listings had its own clean-up (NUL removed); now it gets the same 422."""
    return client.get(LISTINGS, params={"q": "yürüyüş\x00"})


# (sender, field in the error): the three requests of #109 and the listing search.
NUL_PARAMETER_REQUESTS = [
    pytest.param(push_token, "pushToken", id="push-token-path"),
    pytest.param(moderation_kind, "kind", id="moderation-queue-kind"),
    pytest.param(club_search, "q", id="clubs-q"),
    pytest.param(listing_search, "q", id="listings-q"),
]

# Any valid id for the path parameters of the GET routes (all of them are ids).
ANY_ID = "0b5f3b8e-6d4a-4c1e-9f3a-2b7c8d9e0f1a"


def get_requests(app) -> list[tuple[str, str]]:
    """(path, query parameter) for every GET route of the app: each query parameter it declares
    (also those of its dependencies) and one it does not declare. Reads the OpenAPI paths so it
    works the same on every FastAPI version."""
    requests = []
    for template, operations in app.openapi()["paths"].items():
        operation = operations.get("get")
        if operation is None:
            continue
        path = re.sub(r"\{[^}]+\}", ANY_ID, template)
        declared = [
            param["name"] for param in operation.get("parameters", []) if param.get("in") == "query"
        ]
        requests.extend((path, name) for name in [*declared, "undeclared"])
    return requests


def nul_in_every_get_route(client, headers) -> list[str]:
    """Sends a NUL in each query parameter of every GET route, one at a time, as a moderator (so
    the request gets past the role checks). Returns the requests that did not get the NUL error
    of that parameter, with their answer; a 500 is one of them."""
    requests = get_requests(client.app)
    assert len(requests) > 50  # the walk finds the routes and their parameters
    wrong = []
    for path, name in requests:
        response = client.get(path, params={name: "a\x00b"}, headers=headers)
        errors = response.json().get("errors") if response.status_code == 422 else None
        if errors != [nul_error(name)]:
            wrong.append(f"GET {path}?{name}=a%00b -> {response.status_code} {response.text[:150]}")
    return wrong


# Query values without NUL, written in the URL as they are: only %00 decodes to NUL.
ENCODINGS = [
    pytest.param("%C3%87a%C4%9Fla%20%C5%9Eahin%20%F0%9F%8C%B2", id="turkish-and-emoji"),
    pytest.param("%2500", id="text-%00"),
    pytest.param("%25%30%30", id="text-%00-fully-encoded"),
    pytest.param("%C0%80", id="overlong-utf8-nul"),
    pytest.param("%5Cu0000", id="text-backslash-u0000"),
    pytest.param("%5Cx00%5C0", id="text-backslash-x00"),
    pytest.param("%u0000", id="iis-style-u0000"),
    pytest.param("%E2%90%80", id="symbol-for-nul-U+2400"),
    pytest.param("%01%1F%7F", id="other-control-characters"),
    pytest.param("%0A%09a+b", id="line-break-tab-plus"),
]
