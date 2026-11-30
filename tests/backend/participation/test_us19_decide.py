"""US-19 (FR-23, FR-24) kabul testleri ve katılımcı çıkarma (FR-25)
(tests/features/t09_participation_notifications.feature).

Kullanıcıya bildirimler (#42) bildirim servisiyle test edilecek.
"""

from .conftest import (
    API,
    LISTINGS,
    act,
    assert_problem,
    join,
    joined,
    listing,
    new_listing,
    requests_of,
    statuses,
)


def test_us19_s1_approve_a_request(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, capacity=6, joinMode="open")
    for name in ("A", "B", "C"):
        joined(client, people.add(name), item["id"])
    client.patch(
        f"{LISTINGS}/{item['id']}", json={"joinMode": "approval_required"}, headers=organizer
    )
    request = joined(client, people.add("Ali"), item["id"])

    response = act(client, organizer, request["id"], "approve")

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "approved"
    assert listing(client, item["id"])["placesLeft"] == 1


def test_us19_s2_reject_a_request(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer)
    request = joined(client, people.add("Ali"), item["id"])

    response = act(client, organizer, request["id"], "reject", {"reason": "Deneyim gerekli."})

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "rejected"


def test_us19_s3_no_free_places(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, capacity=2)
    first = joined(client, people.add("Ali"), item["id"])
    second = joined(client, people.add("Veli"), item["id"])
    act(client, organizer, first["id"], "approve")

    # İlan dolunca bekleyen istek bekleme listesine geçti (US-19-S4); doğrudan bekleme
    # listesindeki isteği onaylamak mümkün değildir.
    assert_problem(act(client, organizer, second["id"], "approve"), 409, "INVALID_REQUEST_STATE")
    assert statuses(requests_of(client, organizer, item["id"])) == [
        ("Ali", "approved"),
        ("Veli", "waitlisted"),
    ]


def test_us19_s4_pending_requests_move_to_the_waitlist_when_full(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, capacity=3, joinMode="open")
    joined(client, people.add("A"), item["id"])
    client.patch(
        f"{LISTINGS}/{item['id']}", json={"joinMode": "approval_required"}, headers=organizer
    )
    requests = [joined(client, people.add(name), item["id"]) for name in ("B", "C", "D")]

    act(client, organizer, requests[1]["id"], "approve")

    waitlisted = requests_of(client, organizer, item["id"], status="waitlisted")
    assert [r["applicant"]["displayName"] for r in waitlisted] == ["B", "D"]
    assert [r["waitlistPosition"] for r in waitlisted] == [1, 2]


def test_only_the_organizer_can_decide(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer)
    ali = people.add("Ali")
    request = joined(client, ali, item["id"])

    for action in ("approve", "reject", "remove"):
        assert_problem(act(client, ali, request["id"], action), 403, "FORBIDDEN")
    assert_problem(
        client.get(f"{LISTINGS}/{item['id']}/join-requests", headers=ali), 403, "FORBIDDEN"
    )


def test_approve_twice(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer)
    request = joined(client, people.add("Ali"), item["id"])
    act(client, organizer, request["id"], "approve")

    assert_problem(act(client, organizer, request["id"], "approve"), 409, "INVALID_REQUEST_STATE")


def test_unknown_request(client, people):
    response = act(client, people.add("Ece"), "00000000-0000-4000-8000-000000000000", "approve")

    assert_problem(response, 404, "NOT_FOUND")


def test_reject_a_waitlisted_request(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, capacity=2, joinMode="open")
    joined(client, people.add("Ali"), item["id"])
    waiting = joined(client, people.add("Veli"), item["id"])

    assert act(client, organizer, waiting["id"], "reject").json()["status"] == "rejected"


def test_remove_a_participant_offers_the_place(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, capacity=2, joinMode="open")
    ali = people.add("Ali")
    ali_request = joined(client, ali, item["id"])
    veli = people.add("Veli")
    joined(client, veli, item["id"])
    assert listing(client, item["id"], ali)["exactLocation"] is not None

    response = act(client, organizer, ali_request["id"], "remove", {"reason": "Kurallara uymadı."})

    assert response.json()["status"] == "removed"
    # FR-13: çıkarılan kullanıcı tam noktayı artık göremez.
    assert listing(client, item["id"], ali)["exactLocation"] is None
    # FR-25: yer bekleme listesindeki ilk kişiye teklif edilir.
    assert statuses(requests_of(client, organizer, item["id"])) == [
        ("Ali", "removed"),
        ("Veli", "offered"),
    ]
    # Çıkarılan kullanıcı yeniden istek gönderemez.
    assert_problem(join(client, ali, item["id"]), 409, "PREVIOUSLY_REJECTED")


def test_only_approved_participants_can_be_removed(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer)
    request = joined(client, people.add("Ali"), item["id"])

    assert_problem(act(client, organizer, request["id"], "remove"), 409, "INVALID_REQUEST_STATE")


def test_list_filter_and_pagination(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer)
    for name in ("A", "B", "C"):
        joined(client, people.add(name), item["id"])

    page = client.get(
        f"{LISTINGS}/{item['id']}/join-requests",
        params={"page": 2, "pageSize": 2, "status": "pending"},
        headers=organizer,
    ).json()

    assert page["page"] == 2 and page["pageSize"] == 2 and page["totalItems"] == 3
    assert [r["applicant"]["displayName"] for r in page["items"]] == ["C"]


def test_participants_are_visible_to_the_organizer_and_participants(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, joinMode="open")
    ali = people.add("Ali")
    joined(client, ali, item["id"])
    stranger = people.add("Veli")

    for headers in (organizer, ali):
        body = client.get(f"{API}/listings/{item['id']}/participants", headers=headers).json()
        assert body["organizer"]["displayName"] == "Ece"
        assert [p["user"]["displayName"] for p in body["items"]] == ["Ali"]
    assert_problem(
        client.get(f"{API}/listings/{item['id']}/participants", headers=stranger), 403, "FORBIDDEN"
    )
