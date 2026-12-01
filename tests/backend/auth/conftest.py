"""Auth testleri (#24): her test kendi uygulamasını ve bellek içi SQLite veritabanını alır."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  (tabloların metadata'ya kaydolması için)
from app.core.config import get_settings
from app.core.database import get_db
from app.main import create_app
from app.models.base import Base

API = "/api/v1"
PASSWORD = "s3cure-pass"


@pytest.fixture
def session_factory():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, expire_on_commit=False)
    engine.dispose()


@pytest.fixture
def client(session_factory, monkeypatch):
    # bcrypt'in en düşük maliyeti: testler hızlı kalsın.
    monkeypatch.setenv("BCRYPT_ROUNDS", "4")
    # HS256 için en az 32 byte'lık anahtar (kısa anahtarda PyJWT uyarı verir).
    monkeypatch.setenv("JWT_SECRET", "test-secret-of-at-least-32-bytes-long")
    get_settings.cache_clear()
    application = create_app()

    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    application.dependency_overrides[get_db] = override_get_db
    with TestClient(application, raise_server_exceptions=False) as test_client:
        yield test_client
    get_settings.cache_clear()


class FakeClock:
    def __init__(self) -> None:
        self.current = datetime(2026, 11, 20, 9, 0, tzinfo=UTC)

    def now(self) -> datetime:
        return self.current

    def advance(self, **kwargs) -> None:
        self.current += timedelta(**kwargs)


@pytest.fixture
def clock(monkeypatch):
    fake = FakeClock()
    monkeypatch.setattr("app.core.clock.now", fake.now)
    return fake


def register(client, **overrides):
    body = {
        "name": "Deniz Yılmaz",
        "email": "deniz@example.com",
        "password": PASSWORD,
        "isAdult": True,
        "privacyNoticeAccepted": True,
    }
    body.update(overrides)
    return client.post(f"{API}/auth/register", json=body)


def login(client, email="deniz@example.com", password=PASSWORD):
    return client.post(f"{API}/auth/login", json={"email": email, "password": password})


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def count_users(session_factory) -> int:
    with session_factory() as db:
        return db.execute(text("SELECT COUNT(*) FROM users")).scalar_one()


def assert_problem(response, status: int, code: str) -> dict:
    assert response.status_code == status, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["status"] == status
    assert body["code"] == code
    assert body["title"]
    return body
