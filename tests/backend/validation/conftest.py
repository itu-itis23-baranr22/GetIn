"""Requests with a NUL character in a text field (#88), shared by the SQLite and the PostgreSQL
tests. Each sender creates what its request needs (users, a listing) and returns the response.
There are no fixtures here: each test module takes the ones it needs.
"""

import pytest

from ..auth.conftest import API, assert_problem, register
from ..listings.conftest import BELGRAD, LISTINGS, listing_body
from ..participation.conftest import new_listing

NUL_MESSAGE = "Text must not contain NUL characters."


def assert_nul_refused(response, field: str) -> None:
    """422 in the usual problem+json format, with only the NUL error of `field` (camelCase)."""
    body = assert_problem(response, 422, "VALIDATION_FAILED")
    assert body["errors"] == [{"field": field, "code": "value_error", "message": NUL_MESSAGE}]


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
