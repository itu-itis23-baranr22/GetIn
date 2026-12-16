"""US-40: kullanıcı engelleme (FR-38.1 – FR-38.3)."""

import uuid

from .conftest import API, LISTINGS, assert_problem, join, joined, new_listing, profile, user_id


def _block(client, people, blocker: str, blocked: str):
    return client.put(
        f"{API}/users/{user_id(client, people, blocked)}/block", headers=people.h(blocker)
    )


def _titles(client, headers) -> list[str]:
    response = client.get(LISTINGS, headers=headers)
    assert response.status_code == 200, response.text
    return [item["title"] for item in response.json()["items"]]


def test_us40_s1_blocked_user_does_not_see_my_listings(client, people, clock):
    for name in ("Ece", "Ali", "Bora"):
        people.add(name)
    new_listing(client, people.h("Ece"), title="Ece'nin yürüyüşü")
    new_listing(client, people.h("Ali"), title="Ali'nin yürüyüşü")

    assert _block(client, people, "Ece", "Ali").status_code == 204

    assert _titles(client, people.h("Ali")) == ["Ali'nin yürüyüşü"]
    assert sorted(_titles(client, people.h("Bora"))) == ["Ali'nin yürüyüşü", "Ece'nin yürüyüşü"]
    # Engelleyen, engellediğinin ilanlarını görmeye devam eder (sözleşme: tek yön).
    assert "Ali'nin yürüyüşü" in _titles(client, people.h("Ece"))
    # Giriş yapmamış ziyaretçi hepsini görür.
    assert len(_titles(client, {})) == 2


def test_us40_s2_no_join_requests_in_either_direction(client, people):
    for name in ("Ece", "Ali"):
        people.add(name)
    ece_listing = new_listing(client, people.h("Ece"))
    ali_listing = new_listing(client, people.h("Ali"))
    _block(client, people, "Ece", "Ali")

    assert_problem(join(client, people.h("Ali"), ece_listing["id"]), 403, "BLOCKED")
    assert_problem(join(client, people.h("Ece"), ali_listing["id"]), 403, "BLOCKED")


def test_us40_s3_existing_participations_are_kept(client, people):
    for name in ("Org", "Ece", "Ali"):
        people.add(name)
    listing = new_listing(client, people.h("Org"), joinMode="open")
    joined(client, people.h("Ece"), listing["id"])
    joined(client, people.h("Ali"), listing["id"])

    _block(client, people, "Ece", "Ali")

    participants = client.get(
        f"{LISTINGS}/{listing['id']}/participants", headers=people.h("Org")
    ).json()["items"]
    assert sorted(p["user"]["displayName"] for p in participants) == ["Ali", "Ece"]


def test_block_is_idempotent_and_listed(client, people, clock):
    for name in ("Ece", "Ali", "Bora"):
        people.add(name)
    assert _block(client, people, "Ece", "Ali").status_code == 204
    assert _block(client, people, "Ece", "Ali").status_code == 204
    clock.advance(minutes=1)
    assert _block(client, people, "Ece", "Bora").status_code == 204

    response = client.get(f"{API}/users/me/blocks", headers=people.h("Ece"))

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["totalItems"] == 2
    assert [item["displayName"] for item in body["items"]] == ["Bora", "Ali"]
    assert profile(client, people, "Ece", "Ali")["isBlockedByMe"] is True
    assert profile(client, people, "Ali", "Ece")["isBlockedByMe"] is False


def test_unblock(client, people):
    for name in ("Ece", "Ali"):
        people.add(name)
    listing = new_listing(client, people.h("Ece"))
    _block(client, people, "Ece", "Ali")

    url = f"{API}/users/{user_id(client, people, 'Ali')}/block"
    assert client.delete(url, headers=people.h("Ece")).status_code == 204
    assert client.delete(url, headers=people.h("Ece")).status_code == 204  # idempotent

    assert profile(client, people, "Ece", "Ali")["isBlockedByMe"] is False
    assert join(client, people.h("Ali"), listing["id"]).status_code == 201


def test_cannot_block_yourself_or_an_unknown_user(client, people):
    people.add("Ece")

    response = client.put(
        f"{API}/users/{user_id(client, people, 'Ece')}/block", headers=people.h("Ece")
    )
    assert_problem(response, 422, "VALIDATION_FAILED")
    response = client.put(f"{API}/users/{uuid.uuid4()}/block", headers=people.h("Ece"))
    assert_problem(response, 404, "NOT_FOUND")
    response = client.delete(f"{API}/users/{uuid.uuid4()}/block", headers=people.h("Ece"))
    assert_problem(response, 404, "NOT_FOUND")


def test_blocking_requires_sign_in(client, people):
    people.add("Ali")

    response = client.put(f"{API}/users/{user_id(client, people, 'Ali')}/block")
    assert_problem(response, 401, "UNAUTHENTICATED")
