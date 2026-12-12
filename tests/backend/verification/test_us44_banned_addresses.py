"""US-44 (FR-56) kabul testleri: yasaklı adresler ve tek hesapta doğrulama
(tests/features/t04_user_management.feature).

Banlama işleminin kendisi moderasyon API'siyle (#51) gelecek; burada adresler
`bans.ban_addresses()` ile yasaklı listesine eklenir.
"""

from sqlalchemy import text

from .conftest import (
    assert_problem,
    ban,
    confirm_verification,
    register,
    request_verification,
    sign_up,
    verify,
)


def test_us44_s1_same_email_address_in_any_letter_case(client, clock, session_factory):
    sign_up(client, "kaan@example.com")
    ban(session_factory, "kaan@example.com")

    for email in ("kaan@example.com", "Kaan@Example.COM", "  kaan@example.com "):
        assert_problem(register(client, email=email), 409, "EMAIL_BANNED")


def test_us44_s2_same_university_address(client, clock, session_factory, mailbox):
    banned = sign_up(client, "kaan@example.com")
    verify(client, banned, mailbox, "kaan@itu.edu.tr")
    ban(session_factory, "kaan@example.com")

    newcomer = sign_up(client, "kaan.new@example.com")
    response = request_verification(client, newcomer, "Kaan@ITU.edu.tr")

    assert_problem(response, 409, "EMAIL_BANNED")
    assert len(mailbox.sent) == 1  # yalnızca ilk doğrulama e-postası


def test_us44_s3_one_verified_account_per_university_address(client, clock, mailbox):
    first = sign_up(client, "deniz@example.com")
    verify(client, first, mailbox, "deniz@itu.edu.tr")

    second = sign_up(client, "deniz2@example.com")
    response = request_verification(client, second, "deniz@itu.edu.tr")

    assert_problem(response, 409, "STUDENT_EMAIL_ALREADY_USED")


def test_us44_s3_address_verified_elsewhere_while_the_link_was_pending(client, clock, mailbox):
    first = sign_up(client, "deniz@example.com")
    second = sign_up(client, "deniz2@example.com")
    request_verification(client, first, "deniz@itu.edu.tr")
    first_token = mailbox.last_token()
    request_verification(client, second, "deniz@itu.edu.tr")
    second_token = mailbox.last_token()

    assert confirm_verification(client, second_token).status_code == 200
    assert_problem(confirm_verification(client, first_token), 409, "STUDENT_EMAIL_ALREADY_USED")


def test_us44_s4_ban_survives_account_deletion(client, clock, session_factory):
    sign_up(client, "kaan@example.com")
    ban(session_factory, "kaan@example.com")
    with session_factory() as db:  # Hesap silme (US-06) ileride; burada doğrudan silinir.
        db.execute(text("DELETE FROM users WHERE email = 'kaan@example.com'"))
        db.commit()

    assert_problem(register(client, email="kaan@example.com"), 409, "EMAIL_BANNED")


def test_banned_addresses_are_stored_as_hashes(client, clock, session_factory):
    sign_up(client, "kaan@example.com")
    ban(session_factory, "kaan@example.com")

    with session_factory() as db:
        rows = db.execute(text("SELECT email_hash FROM banned_emails")).scalars().all()
    assert len(rows) == 1
    assert "kaan" not in rows[0] and len(rows[0]) == 64


def test_other_addresses_can_still_register(client, clock, session_factory):
    sign_up(client, "kaan@example.com")
    ban(session_factory, "kaan@example.com")

    assert register(client, email="someone@example.com").status_code == 201
