"""US-22 (FR-27, FR-29) kabul testleri: uygulama içi bildirimler ve hatırlatmalar
(tests/features/t09_participation_notifications.feature)."""

from .conftest import (
    LISTINGS,
    NOTIFICATIONS,
    act,
    assert_problem,
    joined,
    new_listing,
    notifications,
    remind,
    starts_in,
    types,
)


def test_us22_s1_in_app_notification_about_the_approval(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer)
    ali = people.add("Ali")
    request = joined(client, ali, item["id"])

    act(client, organizer, request["id"], "approve")

    page = notifications(client, ali)
    assert page["unreadCount"] == 1
    approval = page["items"][0]
    assert approval["type"] == "join_request_approved"
    assert approval["readAt"] is None
    assert approval["title"] == "Request approved"
    assert item["title"] in approval["body"]
    assert approval["target"] == {
        "listingId": item["id"],
        "clubId": None,
        "joinRequestId": request["id"],
    }


def test_organizer_is_notified_of_requests_and_new_participants(client, people, clock):
    organizer = people.add("Ece")
    pending = new_listing(client, organizer, title="Onaylı ilan")
    open_listing = new_listing(client, organizer, title="Açık ilan", joinMode="open")
    joined(client, people.add("Ali"), pending["id"], "ilk yürüyüşüm")
    clock.advance(seconds=1)  # sahte saat donuk; sıralama için
    joined(client, people.add("Veli"), open_listing["id"])

    items = notifications(client, organizer)["items"]

    assert [(n["type"], n["title"]) for n in items] == [
        ("join_request_received", "New participant"),
        ("join_request_received", "New join request"),
    ]
    assert "Veli" in items[0]["body"] and "Ali" in items[1]["body"]


def test_rejection_and_waitlist_are_notified(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, capacity=2)
    ali, veli, zeynep = people.add("Ali"), people.add("Veli"), people.add("Zeynep")
    first = joined(client, ali, item["id"])
    joined(client, veli, item["id"])
    third = joined(client, zeynep, item["id"])
    act(client, organizer, third["id"], "reject")

    act(client, organizer, first["id"], "approve")  # ilan doldu, Veli bekleme listesine

    assert types(client, zeynep) == ["join_request_rejected"]
    assert types(client, veli) == ["join_request_waitlisted"]


def test_waitlist_offer_and_us22_s5_offer_expired(client, people, clock):
    organizer = people.add("Ece")
    item = new_listing(
        client, organizer, capacity=2, joinMode="open", startTime=starts_in(clock, days=3)
    )
    first = joined(client, people.add("Ali"), item["id"])
    veli = people.add("Veli")
    joined(client, veli, item["id"])

    clock.advance(seconds=1)  # sahte saat donuk; sıralama için
    act(client, people.h("Ali"), first["id"], "withdraw")
    offer = notifications(client, people.h("Veli"))["items"][0]
    assert offer["type"] == "waitlist_offer"
    assert "14:00" in offer["body"]  # 2 saatlik süre
    assert types(client, people.h("Ece"))[0] == "participant_left"  # US-21-S1

    clock.advance(hours=2)
    client.get(f"{LISTINGS}/{item['id']}/join-requests", headers=people.h("Ece"))

    assert types(client, people.h("Veli"))[0] == "waitlist_offer_expired"


def test_us18_s7_expired_request_is_notified(client, people, clock):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, startTime=starts_in(clock, hours=2))
    ali = people.add("Ali")
    joined(client, ali, item["id"])
    clock.advance(hours=2)

    client.get(f"{LISTINGS}/{item['id']}/join-requests", headers=people.h("Ece"))

    assert types(client, people.h("Ali")) == ["join_request_expired"]


def test_removed_participant_is_notified(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, joinMode="open")
    ali = people.add("Ali")
    request = joined(client, ali, item["id"])

    act(client, organizer, request["id"], "remove")

    assert types(client, ali) == ["participant_removed"]


def test_listing_change_is_notified_to_approved_participants_only(client, people, clock):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, capacity=2, joinMode="open")
    ali, veli = people.add("Ali"), people.add("Veli")
    joined(client, ali, item["id"])
    joined(client, veli, item["id"])  # bekleme listesinde

    client.patch(f"{LISTINGS}/{item['id']}", json={"title": "Yeni başlık"}, headers=organizer)
    assert types(client, ali) == []  # yalnızca tarih, saat veya yer değişikliği bildirilir

    client.patch(
        f"{LISTINGS}/{item['id']}", json={"startTime": starts_in(clock, days=9)}, headers=organizer
    )

    assert types(client, ali) == ["listing_changed"]
    assert types(client, veli) == []


def test_cancellation_is_notified_to_everyone_affected(client, people):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, capacity=2, joinMode="open")
    ali, veli = people.add("Ali"), people.add("Veli")
    joined(client, ali, item["id"])
    joined(client, veli, item["id"])

    body = client.post(f"{LISTINGS}/{item['id']}/cancel", headers=organizer).json()

    assert body["notifiedUsers"] == 2
    assert types(client, ali) == ["listing_cancelled"]
    assert types(client, veli) == ["listing_cancelled"]


def test_flagged_listing_is_notified_to_the_organizer(client, people):
    organizer = people.add("Ece")

    new_listing(client, organizer, description="Salak olan gelmesin.")

    assert types(client, organizer) == ["content_under_review"]


def test_us22_s3_activity_reminders(client, people, clock, session_factory):
    organizer = people.add("Ece")
    item = new_listing(client, organizer, joinMode="open", startTime=starts_in(clock, hours=30))
    joined(client, people.add("Ali"), item["id"])
    pending_listing = new_listing(client, organizer, startTime=starts_in(clock, hours=30))
    joined(client, people.add("Veli"), pending_listing["id"])  # onaylı değil

    assert remind(session_factory) == 0
    clock.advance(hours=6)  # başlangıca 24 saat
    assert remind(session_factory) == 1
    assert remind(session_factory) == 0  # aynı hatırlatma ikinci kez gitmez
    clock.advance(hours=22)  # başlangıca 2 saat
    assert remind(session_factory) == 1

    reminders = notifications(client, people.h("Ali"))["items"]
    assert [n["type"] for n in reminders] == ["activity_reminder", "activity_reminder"]
    assert "2 hours" in reminders[0]["body"] and "24 hours" in reminders[1]["body"]
    assert types(client, people.h("Veli")) == []


def test_fr29_late_joiner_gets_the_24h_reminder_with_the_real_remaining_time(
    client, people, clock, session_factory
):
    item = new_listing(
        client, people.add("Ece"), joinMode="open", startTime=starts_in(clock, hours=5)
    )
    joined(client, people.add("Ali"), item["id"])

    assert remind(session_factory) == 1

    body = notifications(client, people.h("Ali"))["items"][0]["body"]
    assert "starts in about 5 hours" in body
    clock.advance(hours=3, minutes=30)  # 2 saat hatırlatması yine gider
    assert remind(session_factory) == 1
    assert remind(session_factory) == 0


def test_fr29_no_24h_reminder_in_the_last_two_hours(client, people, clock, session_factory):
    item = new_listing(
        client, people.add("Ece"), joinMode="open", startTime=starts_in(clock, hours=2)
    )
    joined(client, people.add("Ali"), item["id"])
    clock.advance(minutes=75)

    assert remind(session_factory) == 1
    assert remind(session_factory) == 0

    reminders = notifications(client, people.h("Ali"))["items"]
    assert len(reminders) == 1 and "starts in about 45 minutes" in reminders[0]["body"]


def test_mark_read_and_read_all(client, people):
    organizer = people.add("Ece")
    for n in range(3):
        joined(client, people.add(f"U{n}"), new_listing(client, organizer, title=f"İlan {n}")["id"])
    first = notifications(client, organizer)["items"][0]

    assert client.post(f"{NOTIFICATIONS}/{first['id']}/read", headers=organizer).status_code == 204
    page = notifications(client, organizer)
    assert page["unreadCount"] == 2
    assert page["items"][0]["readAt"] is not None
    assert len(notifications(client, organizer, unreadOnly="true")["items"]) == 2

    assert client.post(f"{NOTIFICATIONS}/read-all", headers=organizer).status_code == 204
    assert notifications(client, organizer)["unreadCount"] == 0


def test_notifications_are_private(client, people):
    organizer = people.add("Ece")
    joined(client, people.add("Ali"), new_listing(client, organizer)["id"])
    notification_id = notifications(client, organizer)["items"][0]["id"]

    response = client.post(f"{NOTIFICATIONS}/{notification_id}/read", headers=people.h("Ali"))

    assert_problem(response, 404, "NOT_FOUND")
    assert notifications(client, people.h("Ali"))["items"] == []


def test_pagination_newest_first(client, people, clock):
    organizer = people.add("Ece")
    for n in range(3):
        joined(client, people.add(f"U{n}"), new_listing(client, organizer, title=f"İlan {n}")["id"])
        clock.advance(minutes=1)

    page = notifications(client, people.h("Ece"), page=1, pageSize=2)

    assert page["totalItems"] == 3 and page["pageSize"] == 2
    assert ["İlan 2" in page["items"][0]["body"], "İlan 1" in page["items"][1]["body"]] == [
        True,
        True,
    ]


def test_sign_in_required(client):
    assert_problem(client.get(NOTIFICATIONS), 401, "UNAUTHENTICATED")
