"""US-06 (FR-06.1, FR-06.3): hesap silmede okul doğrulama verileri ve katılımlar."""

import uuid
from datetime import timedelta

from sqlalchemy import text

from app.schemas.common import ISTANBUL

from ..auth.conftest import API, PASSWORD, auth_header, register
from ..listings.conftest import LISTINGS, listing_body
from ..verification import conftest as verification_fixtures
from ..verification.conftest import confirm_verification, request_verification

# Okul doğrulama fixture'ları (İTÜ ve sahte e-posta gönderici) bu modülde de kullanılsın.
mailbox = verification_fixtures.mailbox
seed_itu = verification_fixtures.seed_itu


def sign_up(client, email, name="Deniz"):
    response = register(client, email=email, name=name)
    assert response.status_code == 201, response.text
    return auth_header(response.json()["accessToken"])


def delete_account(client, headers):
    return client.request("DELETE", f"{API}/users/me", json={"password": PASSWORD}, headers=headers)


def test_fr06_university_address_can_be_verified_again_after_deletion(
    client, clock, mailbox, session_factory
):
    """Hash kalsaydı aynı okul adresi yeni hesapta "already used" hatası verirdi."""
    first = sign_up(client, "deniz@example.com")
    request_verification(client, first, "deniz@itu.edu.tr")
    confirm_verification(client, mailbox.last_token())
    client.post(f"{API}/auth/password-reset/request", json={"email": "deniz@example.com"})

    assert delete_account(client, first).status_code == 204

    with session_factory() as db:
        user = db.execute(
            text(
                "SELECT verified_university_id, student_email_hash, verified_at FROM users "
                "WHERE display_name = 'Deleted user'"
            )
        ).one()
        assert tuple(user) == (None, None, None)
        for table in ("student_verification_requests", "password_reset_tokens"):
            assert db.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one() == 0  # noqa: S608
    second = sign_up(client, "deniz2@example.com")
    assert request_verification(client, second, "deniz@itu.edu.tr").status_code == 202


def test_fr06_pending_verification_address_is_removed(client, clock, mailbox, session_factory):
    """Doğrulanmamış okul adresi düz metin durur; silmede o da gider."""
    headers = sign_up(client, "deniz@example.com")
    request_verification(client, headers, "deniz@itu.edu.tr")

    delete_account(client, headers)

    with session_factory() as db:
        assert (
            db.execute(text("SELECT COUNT(*) FROM student_verification_requests")).scalar_one() == 0
        )


def _new_listing(client, headers, **overrides):
    response = client.post(LISTINGS, json=listing_body(**overrides), headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_us06_s4_participation_is_removed_and_the_place_is_offered(client, clock, session_factory):
    organizer = sign_up(client, "ece@example.com", "Ece")
    start = (clock.current + timedelta(hours=10)).astimezone(ISTANBUL).isoformat()
    item = _new_listing(client, organizer, capacity=2, joinMode="open", startTime=start)
    ali = sign_up(client, "ali@example.com", "Ali")
    veli = sign_up(client, "veli@example.com", "Veli")
    ali_request = client.post(f"{LISTINGS}/{item['id']}/join-requests", headers=ali).json()
    client.post(f"{LISTINGS}/{item['id']}/join-requests", headers=veli)

    assert delete_account(client, ali).status_code == 204

    requests = client.get(f"{LISTINGS}/{item['id']}/join-requests", headers=organizer).json()
    assert [(r["applicant"]["displayName"], r["status"]) for r in requests["items"]] == [
        ("Deleted user", "withdrawn"),
        ("Veli", "offered"),
    ]
    with session_factory() as db:
        flag = db.execute(
            text("SELECT last_minute_cancellation FROM join_requests WHERE id = :id"),
            {"id": uuid.UUID(ali_request["id"]).hex},
        ).scalar_one()
    assert flag in (False, 0)  # başlangıca 10 saat kala da ceza yazılmaz


def test_us06_s4_pending_requests_are_withdrawn(client, clock):
    organizer = sign_up(client, "ece@example.com", "Ece")
    item = _new_listing(client, organizer)
    ali = sign_up(client, "ali@example.com", "Ali")
    client.post(f"{LISTINGS}/{item['id']}/join-requests", headers=ali)

    delete_account(client, ali)

    requests = client.get(f"{LISTINGS}/{item['id']}/join-requests", headers=organizer).json()
    assert [r["status"] for r in requests["items"]] == ["withdrawn"]


def _join(client, headers, item) -> None:
    response = client.post(f"{LISTINGS}/{item['id']}/join-requests", headers=headers)
    assert response.status_code == 201, response.text


def _statuses(session_factory, item) -> list[str]:
    with session_factory() as db:
        return sorted(
            db.execute(
                text("SELECT status FROM join_requests WHERE listing_id = :id"),
                {"id": uuid.UUID(item["id"]).hex},
            ).scalars()
        )


def test_fr06_past_participation_is_kept(client, clock, session_factory):
    """FR-06.3 yalnızca yaklaşan etkinlikler içindir: geçmiş katılım kaydı (yoklama, puanlar)
    silinmiş kullanıcıyla kalır (FR-06.6)."""
    organizer = sign_up(client, "ece@example.com", "Ece")
    ali = sign_up(client, "ali@example.com", "Ali")
    soon = (clock.current + timedelta(hours=10)).astimezone(ISTANBUL).isoformat()
    later = (clock.current + timedelta(hours=30)).astimezone(ISTANBUL).isoformat()
    past = _new_listing(client, organizer, joinMode="open", startTime=soon)
    upcoming = _new_listing(client, organizer, joinMode="open", startTime=later)
    _join(client, ali, past)
    _join(client, ali, upcoming)
    clock.advance(hours=12)

    delete_account(client, ali)

    assert _statuses(session_factory, past) == ["approved"]
    assert _statuses(session_factory, upcoming) == ["withdrawn"]


def test_fr06_unanswered_request_of_a_started_activity_is_withdrawn(client, clock, session_factory):
    organizer = sign_up(client, "ece@example.com", "Ece")
    ali = sign_up(client, "ali@example.com", "Ali")
    soon = (clock.current + timedelta(hours=10)).astimezone(ISTANBUL).isoformat()
    item = _new_listing(client, organizer, startTime=soon)
    _join(client, ali, item)
    clock.advance(hours=12)

    delete_account(client, ali)

    assert _statuses(session_factory, item) == ["withdrawn"]


def test_fr06_deleted_account_gets_no_new_notifications(client, clock, session_factory):
    """Geçmiş etkinliğin panosunda üye olarak kalır, ama ona bildirim yazılmaz."""
    organizer = sign_up(client, "ece@example.com", "Ece")
    ali = sign_up(client, "ali@example.com", "Ali")
    veli = sign_up(client, "veli@example.com", "Veli")
    soon = (clock.current + timedelta(hours=10)).astimezone(ISTANBUL).isoformat()
    item = _new_listing(client, organizer, joinMode="open", startTime=soon)
    ali_id = client.get(f"{API}/users/me", headers=ali).json()["id"]
    _join(client, ali, item)
    _join(client, veli, item)
    clock.advance(hours=12)
    delete_account(client, ali)

    response = client.post(
        f"{LISTINGS}/{item['id']}/messages", json={"body": "Teşekkürler!"}, headers=organizer
    )

    assert response.status_code == 201, response.text
    with session_factory() as db:
        recipients = db.execute(
            text("SELECT user_id FROM notifications WHERE type = 'new_message'")
        ).scalars()
        found = set(recipients)
    assert uuid.UUID(ali_id).hex not in found and len(found) == 1  # yalnızca Veli
