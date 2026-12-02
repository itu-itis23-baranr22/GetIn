"""US-07 (FR-07, FR-08) kabul testleri: okul e-postası doğrulama
(tests/features/t05_school_email_verification.feature)."""

import pytest
from sqlalchemy import text

from app.models.category import Category, category_id_for
from app.services.verification_service import UNRECOGNISED_DOMAIN_MESSAGE

from ..listings.conftest import listing_body
from .conftest import (
    API,
    ITU,
    ITU_NAME,
    assert_problem,
    auth_header,
    confirm_verification,
    login,
    request_verification,
    verify,
)


def test_us07_s1_successful_verification(client, student, mailbox):
    response = request_verification(client, student, "yilmazd23@itu.edu.tr")

    assert response.status_code == 202, response.text
    assert response.json() == {
        "email": "yilmazd23@itu.edu.tr",
        "expiresAt": "2026-11-21T12:00:00+03:00",  # 24 saat sonra
    }
    assert len(mailbox.sent) == 1
    assert mailbox.sent[0].to == "yilmazd23@itu.edu.tr"
    assert "http://localhost:5173/verify-student?token=" in mailbox.sent[0].text

    confirmed = confirm_verification(client, mailbox.last_token())

    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json() == {
        "verifiedStudent": {"universityId": str(ITU), "universityName": ITU_NAME},
        "verifiedAt": "2026-11-20T12:00:00+03:00",
    }
    me = client.get(f"{API}/users/me", headers=student).json()
    assert me["verifiedStudent"] == {"universityId": str(ITU), "universityName": ITU_NAME}
    assert me["pendingStudentVerification"] is None


def test_us07_s1_pending_request_is_shown_on_my_profile(client, student):
    request_verification(client, student, "yilmazd23@itu.edu.tr")

    me = client.get(f"{API}/users/me", headers=student).json()

    assert me["verifiedStudent"] is None
    assert me["pendingStudentVerification"]["email"] == "yilmazd23@itu.edu.tr"


def test_us07_s1_address_is_compared_without_case_and_spaces(client, student, mailbox):
    response = request_verification(client, student, "  YilmazD23@ITU.edu.TR ")

    assert response.json()["email"] == "yilmazd23@itu.edu.tr"
    assert mailbox.sent[0].to == "yilmazd23@itu.edu.tr"


def test_us07_s1_subdomains_of_a_university_are_accepted(client, student):
    assert request_verification(client, student, "deniz@ogr.itu.edu.tr").status_code == 202


def test_us07_s1_link_works_on_a_device_without_sign_in(client, student, mailbox):
    request_verification(client, student, "yilmazd23@itu.edu.tr")

    # İstek Authorization başlığı olmadan gönderilir.
    assert confirm_verification(client, mailbox.last_token()).status_code == 200


@pytest.mark.parametrize(
    "email", ["deniz@gmail.com", "deniz@example-college.edu", "deniz@itu.edu.tr.evil.com"]
)
def test_us07_s2_non_university_address(client, student, mailbox, email):
    response = request_verification(client, student, email)

    body = assert_problem(response, 422, "UNRECOGNISED_DOMAIN")
    assert body["detail"] == UNRECOGNISED_DOMAIN_MESSAGE
    assert mailbox.sent == []


def test_us07_s3_expired_link(client, student, mailbox, clock):
    request_verification(client, student, "yilmazd23@itu.edu.tr")
    token = mailbox.last_token()
    clock.advance(hours=24)

    body = assert_problem(confirm_verification(client, token), 400, "VERIFICATION_TOKEN_INVALID")
    assert "expired" in body["detail"]
    # Yeni link istenebilir (24 saatlik oturum da dolduğu için yeniden giriş yapılır).
    headers = auth_header(login(client).json()["accessToken"])
    assert request_verification(client, headers, "yilmazd23@itu.edu.tr").status_code == 202
    assert confirm_verification(client, mailbox.last_token()).status_code == 200


def test_us07_s3_can_request_a_new_link_after_expiry(client, student, mailbox, clock):
    request_verification(client, student, "yilmazd23@itu.edu.tr")
    clock.advance(hours=23, minutes=59)
    request_verification(client, student, "yilmazd23@itu.edu.tr")

    assert confirm_verification(client, mailbox.last_token()).status_code == 200


def test_only_the_latest_link_is_valid(client, student, mailbox):
    request_verification(client, student, "yilmazd23@itu.edu.tr")
    first = mailbox.last_token()
    request_verification(client, student, "yilmazd23@itu.edu.tr")

    assert_problem(confirm_verification(client, first), 400, "VERIFICATION_TOKEN_INVALID")
    assert confirm_verification(client, mailbox.last_token()).status_code == 200


def test_link_can_be_used_only_once(client, student, mailbox):
    request_verification(client, student, "yilmazd23@itu.edu.tr")
    token = mailbox.last_token()
    confirm_verification(client, token)

    assert_problem(confirm_verification(client, token), 400, "VERIFICATION_TOKEN_INVALID")


def test_unknown_token(client):
    response = confirm_verification(client, "not-a-real-token")

    assert_problem(response, 400, "VERIFICATION_TOKEN_INVALID")


def test_already_verified_user_cannot_verify_again(client, student, mailbox):
    verify(client, student, mailbox, "yilmazd23@itu.edu.tr")

    response = request_verification(client, student, "other@itu.edu.tr")

    assert_problem(response, 409, "ALREADY_EXISTS")


def test_sign_in_required(client):
    response = request_verification(client, {}, "yilmazd23@itu.edu.tr")

    assert_problem(response, 401, "UNAUTHENTICATED")


def test_invalid_address(client, student):
    assert_problem(request_verification(client, student, "not-an-email"), 422, "VALIDATION_FAILED")


def test_university_address_is_not_stored_after_verification(
    client, student, mailbox, session_factory
):
    """Veri minimizasyonu: doğrulamadan sonra okul adresinin yalnızca hash'i kalır."""
    verify(client, student, mailbox, "yilmazd23@itu.edu.tr")

    with session_factory() as db:
        dump = " ".join(
            str(row)
            for table in ("users", "student_verification_requests")
            for row in db.execute(text(f"SELECT * FROM {table}")).all()  # noqa: S608
        )
    assert "yilmazd23" not in dump


def test_fr08_badge_is_shown_on_the_organizers_listings(client, student, mailbox, session_factory):
    """FR-08: rozet, doğrulanmış öğrencinin ilanlarında da görünür."""
    with session_factory() as db:
        db.add(Category(id=category_id_for("hiking"), key="hiking", name="Hiking", description="-"))
        db.commit()
    verify(client, student, mailbox, "yilmazd23@itu.edu.tr")

    response = client.post(f"{API}/listings", json=listing_body(), headers=student)

    assert response.status_code == 201, response.text
    assert response.json()["organizer"]["verifiedStudent"] == {
        "universityId": str(ITU),
        "universityName": ITU_NAME,
    }


def test_email_failure_does_not_break_the_request(client, student, mailbox, monkeypatch):
    """NFR-11: e-posta servisi çalışmasa da istek kabul edilir; kullanıcı yeni link isteyebilir."""

    def broken(message):
        raise RuntimeError("smtp down")

    monkeypatch.setattr(mailbox, "send", broken)

    assert request_verification(client, student, "yilmazd23@itu.edu.tr").status_code == 202
