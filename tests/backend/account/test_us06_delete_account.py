"""US-06 (FR-06) kabul testleri: hesabı silme (tests/features/t04_user_management.feature).

Bu PR'da test edilenler: US-06-S1 ve US-06-S2'nin iptal kısmı. Diğer adımlar henüz olmayan
modüllere bağlı ve o modüllerle birlikte test edilecek:
- US-06-S2 bildirim: tests/backend/notifications/test_us06_account_deletion.py (#42).
- US-06-S3 mesajlar "deleted user" adıyla: ilan panosu (T-10). Kullanıcı satırı kaldığı için
  mesajların yazarı korunur.
- US-06-S4 katılımlar: katılım (#34).
- US-06-S5 puanlar: puanlama (#49).
"""

import uuid
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import select, text

from app.models.listing import Listing
from app.models.user import User
from app.services.account_service import (
    DELETED_USER_NAME,
    ORGANIZER_DELETED_REASON,
    WRONG_PASSWORD_MESSAGE,
)

from ..auth.conftest import (
    API,
    PASSWORD,
    assert_problem,
    auth_header,
    count_users,
    login,
    register,
)
from ..listings.conftest import LISTINGS, created, field_errors, sign_up

ME = f"{API}/users/me"
EMAIL = "deniz@example.com"


def delete_account(client, headers, password=PASSWORD):
    return client.request("DELETE", ME, json={"password": password}, headers=headers)


def signed_up(client) -> dict[str, str]:
    response = register(client, email=EMAIL)
    assert response.status_code == 201, response.text
    return auth_header(response.json()["accessToken"])


def stored_user(session_factory, user_id) -> User:
    with session_factory() as db:
        return db.get(User, uuid.UUID(user_id))


# ───────── US-06-S1 ─────────


def test_us06_s1_account_deletion(client, clock, session_factory):
    headers = signed_up(client)
    user_id = client.get(ME, headers=headers).json()["id"]
    assert login(client, password="wrong-password").status_code == 401

    response = delete_account(client, headers)

    assert response.status_code == 204, response.text
    assert response.content == b""
    # Kişisel veriler silindi; satır "silinmiş kullanıcı" olarak kalır.
    user = stored_user(session_factory, user_id)
    assert user.is_deleted
    assert user.deleted_at == clock.now()
    assert user.display_name == DELETED_USER_NAME
    assert EMAIL not in user.email
    assert user.email.endswith("@deleted.invalid")
    with session_factory() as db:
        attempts = db.execute(
            text("SELECT COUNT(*) FROM login_attempts WHERE email = :email"), {"email": EMAIL}
        ).scalar_one()
    assert attempts == 0
    # Artık giriş yapılamaz.
    assert_problem(login(client), 401, "INVALID_CREDENTIALS")


def test_us06_s1_token_is_no_longer_valid_on_any_device(client, clock):
    headers = signed_up(client)
    other_device = auth_header(login(client).json()["accessToken"])

    assert delete_account(client, headers).status_code == 204

    assert_problem(client.get(ME, headers=headers), 401, "UNAUTHENTICATED")
    assert_problem(client.get(ME, headers=other_device), 401, "UNAUTHENTICATED")
    assert_problem(delete_account(client, other_device), 401, "UNAUTHENTICATED")


def test_us06_s1_wrong_password_changes_nothing(client, clock, session_factory):
    headers = signed_up(client)

    response = delete_account(client, headers, password="not-my-password")

    assert field_errors(response) == {"password": WRONG_PASSWORD_MESSAGE}
    assert client.get(ME, headers=headers).status_code == 200
    assert login(client).status_code == 200
    with session_factory() as db:
        assert db.scalar(select(User.deleted_at)) is None


def test_us06_s1_password_is_required(client, clock):
    headers = signed_up(client)

    response = client.request("DELETE", ME, headers=headers)

    assert_problem(response, 422, "VALIDATION_FAILED")
    assert client.get(ME, headers=headers).status_code == 200


def test_us06_s1_requires_sign_in(client):
    assert_problem(
        client.request("DELETE", ME, json={"password": PASSWORD}), 401, "UNAUTHENTICATED"
    )


def test_us06_s1_email_address_can_be_used_again(client, clock, session_factory):
    """Adres kişisel veridir ve saklanmaz; aynı adresle yeni hesap açılabilir (yasaklı adresler
    hariç, FR-56.1)."""
    assert delete_account(client, signed_up(client)).status_code == 204

    assert register(client, email=EMAIL).status_code == 201
    assert count_users(session_factory) == 2
    assert login(client).status_code == 200


def test_us06_s1_other_accounts_are_not_affected(client, clock):
    deleted = signed_up(client)
    other = sign_up(client, "other@example.com", "Mert Katılımcı")

    assert delete_account(client, deleted).status_code == 204

    assert client.get(ME, headers=other).json()["displayName"] == "Mert Katılımcı"


# ───────── US-06-S2 ─────────


def test_us06_s2_upcoming_activities_are_cancelled(client, clock, organizer, other_user):
    upcoming = created(client, organizer)
    later = created(client, organizer, startTime="2026-12-05T10:00:00+03:00")
    others = created(client, other_user)

    assert delete_account(client, organizer).status_code == 204

    for listing in (upcoming, later):
        seen = client.get(f"{LISTINGS}/{listing['id']}", headers=other_user).json()
        assert seen["status"] == "cancelled"
        assert seen["cancelledAt"] == "2026-11-20T12:00:00+03:00"
        assert seen["organizer"]["displayName"] == DELETED_USER_NAME
    # Başkasının ilanına dokunulmaz.
    assert client.get(f"{LISTINGS}/{others['id']}", headers=other_user).json()["status"] == "open"


def test_us06_s2_started_and_cancelled_activities_stay_as_they_are(
    client, clock, organizer, session_factory
):
    started = created(client, organizer, startTime="2026-11-20T13:00:00+03:00")
    cancelled = created(client, organizer)
    client.post(
        f"{LISTINGS}/{cancelled['id']}/cancel", json={"reason": "Yağmur."}, headers=organizer
    )
    clock.advance(hours=2)  # `started` 13:00'te başladı.

    assert delete_account(client, organizer).status_code == 204

    with session_factory() as db:
        rows = {str(row.id): row for row in db.scalars(select(Listing))}
    assert rows[started["id"]].status == "open"
    assert rows[started["id"]].cancelled_at is None
    assert rows[cancelled["id"]].cancel_reason == "Yağmur."


def test_us06_s2_cancel_reason(client, clock, organizer, session_factory):
    listing = created(client, organizer)

    delete_account(client, organizer)

    with session_factory() as db:
        assert db.get(Listing, uuid.UUID(listing["id"])).cancel_reason == (ORGANIZER_DELETED_REASON)


# ───────── migration ─────────


def test_migrations_have_a_single_head():
    config = Config()
    config.set_main_option(
        "script_location", str(Path(__file__).parents[3] / "backend" / "alembic")
    )
    # Zincirin tek bir ucu olmalı; isim merge sırasına göre değişebilir.
    assert len(ScriptDirectory.from_config(config).get_heads()) == 1
