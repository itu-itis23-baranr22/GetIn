"""Okul e-postası doğrulama, şifre sıfırlama ve yasaklı adres testleri (#29, US-32, US-44)."""

import re
import uuid

import pytest
from sqlalchemy import text

from app.api.deps import get_email_sender
from app.models.university import University, UniversityDomain, university_id_for
from app.models.user import User
from app.services import bans
from app.services.email import EmailMessage

from ..auth import conftest as auth_fixtures
from ..auth.conftest import API, PASSWORD, assert_problem, auth_header, login, register

client = auth_fixtures.client
clock = auth_fixtures.clock
session_factory = auth_fixtures.session_factory

__all__ = ["API", "PASSWORD", "assert_problem", "auth_header", "login", "register"]

ITU = university_id_for("itu")
ITU_NAME = "İstanbul Teknik Üniversitesi"


class FakeEmailSender:
    def __init__(self) -> None:
        self.sent: list[EmailMessage] = []

    def send(self, message: EmailMessage) -> None:
        self.sent.append(message)

    def last_token(self, to: str | None = None) -> str:
        messages = [m for m in self.sent if to is None or m.to == to]
        assert messages, "no email was sent"
        match = re.search(r"token=([A-Za-z0-9_-]+)", messages[-1].text)
        assert match
        return match.group(1)


@pytest.fixture(autouse=True)
def seed_itu(session_factory):
    """Migration 0003'teki başlangıç verisi: İTÜ ve itu.edu.tr."""
    with session_factory() as db:
        db.add(University(id=ITU, name=ITU_NAME))
        db.add(UniversityDomain(id=uuid.uuid4(), domain="itu.edu.tr", university_id=ITU))
        db.commit()


@pytest.fixture(autouse=True)
def mailbox(client) -> FakeEmailSender:
    sender = FakeEmailSender()
    client.app.dependency_overrides[get_email_sender] = lambda: sender
    return sender


def sign_up(client, email: str, name: str = "Deniz Yılmaz") -> dict[str, str]:
    response = register(client, email=email, name=name)
    assert response.status_code == 201, response.text
    return auth_header(response.json()["accessToken"])


@pytest.fixture
def student(client, clock) -> dict[str, str]:
    return sign_up(client, "deniz@example.com")


def request_verification(client, headers, email: str):
    return client.post(
        f"{API}/users/me/student-verification", json={"email": email}, headers=headers
    )


def confirm_verification(client, token: str):
    return client.post(f"{API}/student-verification/confirm", json={"token": token})


def verify(client, headers, mailbox, email: str) -> None:
    assert request_verification(client, headers, email).status_code == 202
    assert confirm_verification(client, mailbox.last_token(email)).status_code == 200


def make_moderator(session_factory, email: str) -> None:
    with session_factory() as db:
        db.execute(text("UPDATE users SET role = 'moderator' WHERE email = :e"), {"e": email})
        db.commit()


def ban(session_factory, email: str) -> None:
    """Banlama #51'de gelecek; burada adresler doğrudan yasaklı listesine eklenir."""
    with session_factory() as db:
        user = db.query(User).filter(User.email == email).one()
        bans.ban_addresses(db, user)
        db.commit()
