"""İlan testleri (#28). Auth testlerinin uygulama, veritabanı ve saat fixture'larını kullanır."""

import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import text

from app.api.deps import get_text_classifier
from app.models.category import Category, category_id_for
from app.models.moderation import ModerationKeyword
from app.models.university import University
from app.moderation import DEFAULT_KEYWORDS
from app.moderation.text import normalize
from app.recommendations.default_categories import DEFAULT_CATEGORIES

from ..auth import conftest as auth_fixtures
from ..auth.conftest import API, assert_problem, auth_header, register

# Auth testlerinin fixture'ları bu klasörde de kullanılsın.
client = auth_fixtures.client
clock = auth_fixtures.clock
session_factory = auth_fixtures.session_factory

__all__ = ["API", "assert_problem", "auth_header", "register"]

LISTINGS = f"{API}/listings"
HIKING = category_id_for("hiking")
CLIMBING = category_id_for("climbing")
# Belgrad Ormanı, Neşet Suyu girişi (Sarıyer).
BELGRAD = {"lat": 41.1795, "lng": 28.985, "address": "Neşet Suyu girişi, Bahçeköy, Sarıyer"}
# Moda sahili (Kadıköy).
MODA = {"lat": 40.982, "lng": 29.025, "address": "Moda sahili, Kadıköy"}


@pytest.fixture(autouse=True)
def seed_categories(session_factory):
    """Migration 0002'deki sabit kategoriler (testlerde tablolar create_all ile kurulur)."""
    with session_factory() as db:
        for category in DEFAULT_CATEGORIES:
            db.add(
                Category(
                    id=category_id_for(category.category_id),
                    key=category.category_id,
                    name=category.name,
                    description=category.description,
                )
            )
        db.commit()


@pytest.fixture(autouse=True)
def keyword_moderation(client, session_factory):
    """Gemini'ye istek gitmesin: yalnızca anahtar kelime listesiyle denetim (FR-46). Liste,
    migration 0007'deki gibi varsayılan kelimelerle doldurulur."""
    client.app.dependency_overrides[get_text_classifier] = lambda: None
    with session_factory() as db:
        seen = set()
        for keyword in DEFAULT_KEYWORDS:
            key = normalize(keyword.text)
            if key in seen:
                continue
            seen.add(key)
            db.add(
                ModerationKeyword(
                    id=uuid.uuid4(),
                    keyword=keyword.text,
                    normalized=key,
                    category=keyword.category.value,
                    created_at=datetime.now(UTC),
                )
            )
        db.commit()


@pytest.fixture
def itu(session_factory) -> uuid.UUID:
    university_id = uuid.uuid4()
    with session_factory() as db:
        db.add(University(id=university_id, name="İstanbul Teknik Üniversitesi"))
        db.commit()
    return university_id


def listing_body(**overrides) -> dict:
    body = {
        "title": "Belgrad Ormanı sabah yürüyüşü",
        "categoryId": str(HIKING),
        "description": "Kolay tempolu 8 km yürüyüş, ardından kahvaltı.",
        # FakeClock 2026-11-20 09:00 UTC'de başlar.
        "startTime": "2026-11-28T09:00:00+03:00",
        "durationMinutes": 180,
        "location": dict(BELGRAD),
        "capacity": 8,
        "difficulty": "beginner",
        "requirements": "Rahat yürüyüş ayakkabısı ve su.",
        "cost": {"type": "free"},
        "joinMode": "approval_required",
    }
    body.update(overrides)
    return body


def sign_up(client, email: str, name: str = "Deniz Yılmaz") -> dict[str, str]:
    """Yeni kullanıcı açar ve Authorization başlığını döner."""
    response = register(client, email=email, name=name)
    assert response.status_code == 201, response.text
    return auth_header(response.json()["accessToken"])


@pytest.fixture
def organizer(client, clock) -> dict[str, str]:
    return sign_up(client, "organizer@example.com", "Ece Organizatör")


@pytest.fixture
def other_user(client, clock) -> dict[str, str]:
    return sign_up(client, "other@example.com", "Mert Katılımcı")


def create_listing(client, headers, **overrides):
    return client.post(LISTINGS, json=listing_body(**overrides), headers=headers)


def created(client, headers, **overrides) -> dict:
    response = create_listing(client, headers, **overrides)
    assert response.status_code == 201, response.text
    return response.json()


def field_errors(response) -> dict[str, str]:
    body = assert_problem(response, 422, "VALIDATION_FAILED")
    return {error["field"]: error["message"] for error in body["errors"]}


def listing_count(session_factory) -> int:
    with session_factory() as db:
        return db.execute(text("SELECT COUNT(*) FROM listings")).scalar_one()


def at(*args) -> datetime:
    return datetime(*args, tzinfo=UTC)
