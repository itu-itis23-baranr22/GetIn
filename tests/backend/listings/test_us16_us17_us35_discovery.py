"""Keşif, arama ve mesafe (#33, WBS-8.1; FR-13, FR-17 – FR-21, FR-45): GET /listings.

Kabul senaryoları: US-16, US-17 (API kısmı), US-35 (tests/features/t08_discovery.feature) ve
US-12-S3, S4 (tests/features/t06_activity_listings.feature).

Her test SQLite'ta çalışır; TEST_DATABASE_URL bir PostgreSQL veritabanını gösteriyorsa orada da
çalışır, çünkü haversine ve metin araması iki veritabanında farklı fonksiyonlara dayanır. Her
PostgreSQL testi kendi şemasını açar ve sonunda siler; veritabanındaki verilere dokunulmaz.
"""

import math
import os
import sqlite3
import uuid
from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, event, select, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.models.base import Base
from app.models.category import category_id_for
from app.models.club import Club
from app.models.embedding import CategoryEmbedding, ListingEmbedding
from app.models.listing import (
    Audience,
    CostType,
    Difficulty,
    Listing,
    ListingStatus,
    ModerationStatus,
)
from app.models.participation import JoinRequestStatus
from app.models.user import User
from app.schemas.common import ISTANBUL
from app.services import listing_service
from app.services.geo import bounding_box, distance_km, resolve_public_area

from ..recommendations_api.conftest import add_listing, add_request
from .conftest import API, BELGRAD, LISTINGS, MODA, assert_problem, field_errors, sign_up

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "").strip()
POSTGRES = pytest.param(
    "postgresql",
    marks=pytest.mark.skipif(
        not TEST_DATABASE_URL.startswith("postgresql"),
        reason="TEST_DATABASE_URL is not a PostgreSQL database",
    ),
)
# İTÜ Ayazağa.
POINT = {"lat": 41.1055, "lng": 29.0250}


# ───────── veritabanları ─────────


def _sqlite_engine():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )

    @event.listens_for(engine, "connect")
    def add_math_functions(connection, _record):
        """Bazı SQLite derlemelerinde trigonometri fonksiyonları yoktur."""
        try:
            connection.execute("SELECT radians(1), sin(1), cos(1)")
        except sqlite3.OperationalError:
            for name in ("radians", "sin", "cos"):
                connection.create_function(name, 1, getattr(math, name), deterministic=True)

    return engine


@pytest.fixture(params=["sqlite", POSTGRES])
def session_factory(request):
    """conftest'teki bellek içi SQLite yerine: aynı testler iki veritabanında."""
    if request.param == "sqlite":
        engine = _sqlite_engine()
        Base.metadata.create_all(engine)
        yield sessionmaker(bind=engine, expire_on_commit=False)
        engine.dispose()
        return
    schema = f"test_discovery_{uuid.uuid4().hex[:12]}"
    admin = create_engine(TEST_DATABASE_URL)
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = create_engine(TEST_DATABASE_URL, connect_args={"options": f"-c search_path={schema}"})
    try:
        # Embedding tabloları pgvector tipini ister; bu testler kullanmaz.
        skipped = {ListingEmbedding.__table__, CategoryEmbedding.__table__}
        Base.metadata.create_all(
            engine, tables=[table for table in Base.metadata.sorted_tables if table not in skipped]
        )
        yield sessionmaker(bind=engine, expire_on_commit=False)
    finally:
        engine.dispose()
        with admin.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


# ───────── yardımcılar ─────────


@pytest.fixture(autouse=True)
def frozen_clock(clock):
    """2026-11-20 09:00 UTC."""
    return clock


def id_of(session_factory, email: str) -> uuid.UUID:
    with session_factory() as db:
        return db.scalar(select(User.id).where(User.email == email))


@pytest.fixture
def organizer_id(organizer, session_factory) -> uuid.UUID:
    return id_of(session_factory, "organizer@example.com")


@pytest.fixture
def add(session_factory, organizer_id):
    """İlanı doğrudan veritabanına yazar; varsayılan: 2 gün sonra, hiking, ücretsiz, Belgrad."""

    def _add(title: str, *, location=BELGRAD, category="hiking", owner=None, **fields) -> str:
        area = resolve_public_area(location["lat"], location["lng"])
        values = {
            "location_lat": location["lat"],
            "location_lng": location["lng"],
            "location_address": location["address"],
            "area_district": area.district,
            "area_city": area.city,
            "area_center_lat": area.center_lat,
            "area_center_lng": area.center_lng,
        }
        return str(
            add_listing(
                session_factory,
                owner or organizer_id,
                category,
                title=title,
                **{**values, **fields},
            )
        )

    return _add


def paid(amount) -> dict:
    return {"cost_type": CostType.ESTIMATED, "cost_amount": Decimal(str(amount))}


def search(client, headers=None, **params) -> dict:
    response = client.get(LISTINGS, params=params, headers=headers or {})
    assert response.status_code == 200, response.text
    return response.json()


def titles(client, headers=None, **params) -> list[str]:
    return [item["title"] for item in search(client, headers, **params)["items"]]


def rejected(client, *fields, headers=None, **params) -> None:
    response = client.get(LISTINGS, params=params, headers=headers or {})
    assert set(field_errors(response)) == set(fields)


# ───────── US-16: liste ve filtreler ─────────


def test_us16_s1_default_list(client, add):
    add("full", days=1, status=ListingStatus.FULL)
    add("later", days=5)
    add("sooner", days=0.5)
    add("cancelled", days=2, status=ListingStatus.CANCELLED)
    add("completed", days=2, status=ListingStatus.COMPLETED)
    add("draft", days=2, status=ListingStatus.DRAFT)
    add("started", days=-0.1)
    add("starting now", days=0)

    page = search(client)

    assert [(i["title"], i["status"], i["waitlistOnly"]) for i in page["items"]] == [
        ("sooner", "open", False),
        ("full", "full", True),
        ("later", "open", False),
    ]
    assert page["totalItems"] == 3


def test_us16_s1_started_listing_disappears_as_time_passes(client, add, clock):
    add("soon", days=1)
    assert titles(client) == ["soon"]

    clock.advance(days=1)

    assert titles(client) == []


@pytest.mark.parametrize("status", [ModerationStatus.UNDER_REVIEW, ModerationStatus.REMOVED])
def test_fr45_hidden_listings_are_not_discovered_by_anyone(
    client, add, organizer, other_user, session_factory, status
):
    """FR-45.3: inceleme, ilanı organizatör ve onaylı katılımcılar için de keşiften çıkarır."""
    listing_id = add("hidden", moderation_status=status)
    add_request(session_factory, uuid.UUID(listing_id), id_of(session_factory, "other@example.com"))

    for headers in ({}, organizer, other_user):
        assert titles(client, headers) == []


def test_us16_s2_combined_filters(client, add):
    add("match")
    add("wrong category", category="climbing")
    add("wrong difficulty", difficulty=Difficulty.ADVANCED)
    add("not free", **paid(100))

    assert titles(
        client, category=str(category_id_for("hiking")), difficulty="beginner", freeOnly=True
    ) == ["match"]


def test_us16_s2_several_categories_and_difficulties(client, add):
    add("hike", days=1)
    add("climb", days=2, category="climbing", difficulty=Difficulty.ADVANCED)
    add("bike", days=3, category="cycling")
    add("hard hike", days=4, difficulty=Difficulty.INTERMEDIATE)

    categories = [str(category_id_for("hiking")), str(category_id_for("climbing"))]
    assert titles(client, category=categories) == ["hike", "climb", "hard hike"]
    assert titles(client, category=categories, difficulty=["beginner", "advanced"]) == [
        "hike",
        "climb",
    ]


def test_us16_s2_date_range_is_inclusive(client, add, clock):
    for days in (1, 2, 3):
        add(f"day {days}", days=days)
    start = (clock.current + timedelta(days=1)).isoformat()
    # Aynı an, İstanbul offset'iyle.
    end = (clock.current + timedelta(days=2)).astimezone(ISTANBUL).isoformat()

    assert titles(client, **{"from": start}) == ["day 1", "day 2", "day 3"]
    assert titles(client, to=end) == ["day 1", "day 2"]
    assert titles(client, **{"from": end, "to": end}) == ["day 2"]

    # Aynı günün başı ve sonu geçerlidir.
    same_day_start = "2026-11-22T00:00:00+03:00"
    same_day_end = "2026-11-22T23:59:59+03:00"
    assert titles(client, **{"from": same_day_start, "to": same_day_end}) == ["day 2"]

    # Ters tarih aralığı (from > to) 422 VALIDATION_FAILED döner.
    reversed_resp = client.get(LISTINGS, params={"from": end, "to": start})
    body = assert_problem(reversed_resp, 422, "VALIDATION_FAILED")
    assert body["errors"] == [
        {
            "field": "to",
            "code": "invalid_date_range",
            "message": "End date must be on or after the start date.",
        }
    ]


def test_us16_s2_max_cost_always_matches_free_listings(client, add):
    add("free", days=1)
    add("cheap", days=2, **paid("300.00"))
    add("expensive", days=3, **paid("300.01"))

    assert titles(client, maxCost=300) == ["free", "cheap"]
    assert titles(client, maxCost=0) == ["free"]
    assert titles(client, maxCost="300.01") == ["free", "cheap", "expensive"]
    assert titles(client, maxCost=300, freeOnly=True) == ["free"]
    assert titles(client, freeOnly=False) == ["free", "cheap", "expensive"]


def test_us16_s3_distance_filter(client, add):
    add("sariyer", days=1)
    add("kadikoy", days=2, location=MODA)

    assert titles(client, **POINT, radiusKm=10) == ["sariyer"]
    assert titles(client, **POINT, radiusKm=15) == ["sariyer", "kadikoy"]
    assert titles(client, **POINT, radiusKm=1) == []


def test_us16_s3_the_radius_matches_the_python_distance(client, add):
    """SQL haversine ile services/geo.distance_km aynı sonucu verir (yuvarlanmamış mesafede)."""
    area = resolve_public_area(MODA["lat"], MODA["lng"])
    add("kadikoy", location=MODA)
    km = distance_km(POINT["lat"], POINT["lng"], area.center_lat, area.center_lng)

    assert titles(client, **POINT, radiusKm=km + 0.001) == ["kadikoy"]
    assert titles(client, **POINT, radiusKm=km - 0.001) == []


@pytest.mark.parametrize(
    ("center", "point"),
    [
        ((0.0, 179.95), {"lat": 0.0, "lng": -179.95}),  # tarih değiştirme çizgisi: ~11 km
        ((0.0, -179.95), {"lat": 0.0, "lng": 179.95}),
        ((89.95, 10.0), {"lat": 89.95, "lng": -170.0}),  # kutbun iki yanı: ~11 km
        ((-89.95, 10.0), {"lat": -89.95, "lng": -170.0}),
    ],
)
def test_us16_s3_distance_across_the_antimeridian_and_the_poles(client, add, center, point):
    add("far away", area_center_lat=center[0], area_center_lng=center[1])

    assert titles(client, **point, radiusKm=12) == ["far away"]
    assert titles(client, **point, radiusKm=10) == []


def test_us16_s3_bounding_box_never_cuts_the_circle():
    """Kutu yalnızca hız içindir: dairedeki her nokta kutunun içinde kalmalı."""
    for lat in (-85.0, -41.1, 0.0, 41.1, 85.0):
        for km in (1.0, 10.0, 100.0):
            box = bounding_box(lat, 29.0, km)
            for bearing in range(0, 360, 5):
                phi, d, theta = math.radians(lat), km * 0.9999 / 6371.0, math.radians(bearing)
                phi2 = math.asin(
                    math.sin(phi) * math.cos(d) + math.cos(phi) * math.sin(d) * math.cos(theta)
                )
                lng2 = 29.0 + math.degrees(
                    math.atan2(
                        math.sin(theta) * math.sin(d) * math.cos(phi),
                        math.cos(d) - math.sin(phi) * math.sin(phi2),
                    )
                )
                assert box.min_lat <= math.degrees(phi2) <= box.max_lat
                assert box.lng_range is None or box.lng_range[0] <= lng2 <= box.lng_range[1]


def test_us16_s4_no_results(client, add):
    add("hike")

    page = search(client, category=str(category_id_for("camping")))

    assert page == {"page": 1, "pageSize": 20, "totalItems": 0, "items": []}


def test_us16_s4_unknown_category_or_club_is_an_empty_list(client, add):
    add("hike")

    assert titles(client, category=str(uuid.uuid4())) == []
    assert titles(client, clubId=str(uuid.uuid4())) == []


# ───────── US-17: harita ─────────


def test_us17_s1_listings_around_me_at_approximate_positions(client, add):
    add("near")
    add("far", location=MODA)

    items = search(client, **POINT, radiusKm=10)["items"]

    assert [item["title"] for item in items] == ["near"]
    area = resolve_public_area(BELGRAD["lat"], BELGRAD["lng"])
    assert items[0]["publicArea"] == {
        "district": "Sarıyer",
        "city": "İstanbul",
        "center": {"lat": area.center_lat, "lng": area.center_lng},
    }


def test_us17_s2_listings_around_a_chosen_point(client, add):
    add("near me")
    add("near the chosen point", location=MODA)

    assert titles(client, lat=40.99, lng=29.03, radiusKm=5) == ["near the chosen point"]


def test_us17_s3_summary_for_a_marker(client, add):
    listing_id = add("Belgrad yürüyüşü", **paid(350))

    item = search(client, **POINT)["items"][0]

    assert item["id"] == listing_id
    assert item["category"] == {"id": str(category_id_for("hiking")), "name": "Hiking"}
    assert item["startTime"] == "2026-11-22T12:00:00+03:00"
    assert item["cost"] == {"type": "estimated", "amountPerPerson": 350.0, "currency": "TRY"}
    assert item["capacity"] == 8
    assert item["placesLeft"] == 7
    assert item["organizer"]["displayName"] == "Ece Organizatör"
    assert client.get(f"{LISTINGS}/{item['id']}").status_code == 200


def test_us17_distance_without_a_radius_does_not_filter(client, add):
    add("sariyer", days=1)
    add("kadikoy", days=2, location=MODA)

    items = search(client, **POINT)["items"]

    assert [(item["title"], item["distanceKm"]) for item in items] == [
        ("sariyer", 7),
        ("kadikoy", 13),
    ]
    assert [item["distanceKm"] for item in search(client)["items"]] == [None, None]


# ───────── US-12: gizlilik ─────────


def test_us12_s4_distances_are_measured_to_the_district_centre(client, add):
    """Aynı ilçedeki iki farklı nokta, her yerden aynı mesafededir."""
    add("a", days=1)
    add("b", days=2, location={"lat": 41.1105, "lng": 29.0205, "address": "Maslak"})
    area = resolve_public_area(BELGRAD["lat"], BELGRAD["lng"])

    for lat, lng in ((41.1795, 28.985), (41.1055, 29.025), (40.99, 29.03), (41.1105, 29.0205)):
        a, b = (item["distanceKm"] for item in search(client, lat=lat, lng=lng)["items"])
        expected = round(distance_km(lat, lng, area.center_lat, area.center_lng))
        assert a == b == expected
        assert isinstance(a, int)


def test_us12_s4_the_radius_does_not_reveal_the_point(client, add):
    """Buluşma noktasının tam üstünden 1 km ile aramak da ilanı bulmaz: merkez 5 km uzakta."""
    add("hike")

    assert titles(client, lat=BELGRAD["lat"], lng=BELGRAD["lng"], radiusKm=1) == []


def test_us12_s3_s4_no_response_contains_the_exact_location(
    client, add, organizer, other_user, session_factory
):
    """Aramada tam nokta kimseye, organizatöre ve onaylı katılımcıya da dönmez."""
    exact = {"lat": 41.176543, "lng": 28.987654, "address": "Gizli buluşma kapısı 42"}
    listing_id = add("hike", location=exact)
    add_request(session_factory, uuid.UUID(listing_id), id_of(session_factory, "other@example.com"))

    requests = [
        ({}, {}),
        ({}, {**POINT, "radiusKm": 50}),
        ({}, {"lat": 41.18, "lng": 28.98}),
        (other_user, {"q": "hike"}),
        (organizer, {"organizer": "me"}),
    ]
    for headers, params in requests:
        response = client.get(LISTINGS, params=params, headers=headers)
        assert response.json()["totalItems"] == 1
        for secret in ("41.1765", "28.9876", exact["address"], "exactLocation", "location"):
            assert secret not in response.text
        assert set(response.json()["items"][0]["publicArea"]["center"]) == {"lat", "lng"}


def test_us12_s4_the_address_cannot_be_searched(client, add):
    add("hike")

    assert titles(client, q="Neşet Suyu") == []


# ───────── US-35: anahtar kelime ─────────


def test_us35_s1_keyword_search_in_title_and_description(client, add):
    add("Laser Tag gecesi", days=1)
    add("Arena", days=2, description="Hep birlikte LASER TAG oynuyoruz.")
    add("Tag laser", days=3)
    add("Yürüyüş", days=4)

    assert titles(client, q="laser tag") == ["Laser Tag gecesi", "Arena"]
    assert titles(client, q="  laser tag ") == ["Laser Tag gecesi", "Arena"]
    assert len(titles(client, q="   ")) == 4


@pytest.mark.parametrize("keyword", ["istanbul", "İSTANBUL", "ISTANBUL", "ıstanbul", "İstanbul"])
@pytest.mark.parametrize("title", ["İstanbul turu", "istanbul turu", "ISTANBUL TURU"])
def test_us35_s1_dotted_and_dotless_i_match(client, add, keyword, title):
    add(title)

    assert titles(client, q=keyword) == [title]


@pytest.mark.parametrize(
    ("title", "keyword"),
    [
        ("IŞIKLI YÜRÜYÜŞ", "ışıklı yürüyüş"),
        ("Çığır Öğle", "ÇIĞIR ÖĞLE"),
        ("DAĞ", "dağ"),
        ("şölen", "ŞÖLEN"),
        ("Kadıköy yürüyüşü", "kadikoy"),
        ("Kadıköy yürüyüşü", "KADIKÖY"),
        ("SATRANÇ gecesi", "satranc"),
        ("BİSİKLET turu", "bisiklet"),
        ("bisiklet turu", "BİSİKLET"),
        ("Belgrad yürüyüşü", "yuruyusu"),
        ("Boğaz turu", "bogaz"),
        ("Işıklı Çığır Öğle Şöleni", "isikli cigir ogle soleni"),
    ],
)
def test_us35_s1_turkish_letters_are_case_insensitive(client, add, title, keyword):
    add(title)

    assert titles(client, q=keyword) == [title]


def test_us35_s1_ascii_search_matches_public_district_but_not_exact_address(client, add):
    add("Sahil yürüyüşü", location=MODA, days=1)
    add("Orman turu", location=BELGRAD, days=2)

    assert titles(client, q="kadikoy") == ["Sahil yürüyüşü"]
    assert titles(client, q="sariyer") == ["Orman turu"]
    assert titles(client, q="neset suyu") == []


@pytest.mark.parametrize("keyword", ["%", "_", "\\", "/", "100%", "a_b"])
def test_us35_s1_wildcards_are_plain_characters(client, add, keyword):
    add("plain", days=1)
    add(f"has {keyword} inside", days=2)

    assert titles(client, q=keyword) == [f"has {keyword} inside"]


def test_us35_s1_null_character_in_the_keyword_is_refused(client, add):
    """NUL'lu `q` eskiden temizlenip aranıyordu; artık diğer parametreler gibi 422 (#109)."""
    add("hike")

    response = client.get(LISTINGS, params={"q": "hi\x00ke"})

    body = assert_problem(response, 422, "VALIDATION_FAILED")
    assert body["errors"] == [
        {"field": "q", "code": "value_error", "message": "Text must not contain NUL characters."}
    ]


def test_us35_s2_keyword_with_filters(client, add):
    add("Laser tag", days=1)
    add("Laser tag pro", days=2, **paid(200))
    add("Hike", days=3)

    assert titles(client, q="laser tag", freeOnly=True) == ["Laser tag"]


# ───────── erişim ─────────


@pytest.mark.parametrize("signed_in", [False, True])
def test_fr09_restricted_listings_are_shown_to_everyone(
    client, add, itu, other_user, session_factory, organizer_id, signed_in
):
    """Kısıt yalnızca katılımı engeller (FR-09, FR-16.2); ilan detayı da herkese açıktır."""
    club = add_club(session_factory, itu, organizer_id)
    add("students", days=1, audience=Audience.VERIFIED_STUDENTS)
    add("itu", days=2, audience=Audience.ONE_UNIVERSITY, restricted_university_id=itu)
    add("members", days=3, audience=Audience.CLUB_MEMBERS, club_id=club)

    items = search(client, other_user if signed_in else None)["items"]

    assert [(item["title"], item["audience"]) for item in items] == [
        ("students", "verified_students"),
        ("itu", "one_university"),
        ("members", "club_members"),
    ]


def add_club(session_factory, university_id, requester_id) -> uuid.UUID:
    from app.core import clock as app_clock

    club_id = uuid.uuid4()
    with session_factory() as db:
        db.add(
            Club(
                id=club_id,
                name="İTÜ Dağcılık",
                name_key="itu dagcilik",
                university_id=university_id,
                description="Dağcılık kulübü",
                logo_url="https://cdn.example.com/club.png",
                status="active",
                requested_by_id=requester_id,
                created_at=app_clock.now(),
                updated_at=app_clock.now(),
            )
        )
        db.commit()
    return club_id


def test_fr17_official_events_of_a_club(client, add, itu, session_factory, organizer_id):
    club = add_club(session_factory, itu, organizer_id)
    add("official", club_id=club)
    add("other")

    items = search(client, clubId=str(club))["items"]

    assert [item["title"] for item in items] == ["official"]
    assert items[0]["club"] == {
        "id": str(club),
        "name": "İTÜ Dağcılık",
        "logoUrl": "https://cdn.example.com/club.png",
    }
    assert [item["club"] is None for item in search(client, q="other")["items"]] == [True]


def test_invalid_token_is_refused(client, add):
    response = client.get(LISTINGS, headers={"Authorization": "Bearer not-a-token"})

    assert_problem(response, 401, "UNAUTHENTICATED")


def test_suspended_account_is_refused(client, other_user, session_factory, clock):
    with session_factory() as db:
        user = db.scalar(select(User).where(User.email == "other@example.com"))
        user.suspended_until = clock.current + timedelta(days=1)
        db.commit()

    assert_problem(client.get(LISTINGS, headers=other_user), 403, "ACCOUNT_SUSPENDED")


def test_places_left_counts_participants_and_active_offers(
    client, add, other_user, session_factory
):
    listing_id = uuid.UUID(add("hike", capacity=4))
    sign_up(client, "third@example.com")
    add_request(session_factory, listing_id, id_of(session_factory, "other@example.com"))
    add_request(
        session_factory,
        listing_id,
        id_of(session_factory, "third@example.com"),
        JoinRequestStatus.OFFERED,
    )

    assert search(client)["items"][0]["placesLeft"] == 1


# ───────── organizer=me ─────────


@pytest.fixture
def my_listings(add, other_user, session_factory):
    add("open", days=5)
    add("full", days=4, status=ListingStatus.FULL)
    add("draft", days=3, status=ListingStatus.DRAFT)
    add("cancelled", days=2, status=ListingStatus.CANCELLED)
    add("under review", days=1, moderation_status=ModerationStatus.UNDER_REVIEW)
    add("started", days=-1)
    add("completed", days=-2, status=ListingStatus.COMPLETED)
    add("removed", days=-3, moderation_status=ModerationStatus.REMOVED)
    add(
        "removed after cancel",
        days=-4,
        status=ListingStatus.CANCELLED,
        moderation_status=ModerationStatus.REMOVED,
    )
    add("someone else's", owner=id_of(session_factory, "other@example.com"))


def test_organizer_me_lists_every_state_newest_start_first(client, organizer, my_listings):
    items = search(client, organizer, organizer="me")["items"]

    assert [(item["title"], item["status"]) for item in items] == [
        ("open", "open"),
        ("full", "full"),
        ("draft", "draft"),
        ("cancelled", "cancelled"),
        ("under review", "under_review"),
        ("started", "started"),
        ("completed", "completed"),
        ("removed", "under_review"),
        ("removed after cancel", "cancelled"),
    ]


@pytest.mark.parametrize("status", [status.value for status in ListingStatus])
def test_organizer_me_status_filters_by_the_shown_status(client, organizer, my_listings, status):
    items = search(client, organizer, organizer="me")["items"]
    expected = [item["title"] for item in items if item["status"] == status]

    assert expected
    assert titles(client, organizer, organizer="me", status=status) == expected


def test_organizer_me_several_states_and_other_filters(client, organizer, my_listings):
    assert titles(client, organizer, organizer="me", status=["open", "started"]) == [
        "open",
        "started",
    ]
    assert titles(client, organizer, organizer="me", q="FULL") == ["full"]


def test_organizer_me_requires_sign_in(client, add):
    assert_problem(client.get(LISTINGS, params={"organizer": "me"}), 401, "UNAUTHENTICATED")


def test_sql_status_equals_effective_status(session_factory, add, clock):
    """effective_status iki biçimde yazılı (Python ve SQL); her durumda aynı sonucu verir."""
    for status in ListingStatus:
        for moderation in ModerationStatus:
            for days in (-1, 0, 1):
                add("x", days=days, status=status, moderation_status=moderation)
    now = clock.current

    with session_factory() as db:
        rows = db.execute(
            select(Listing, listing_service.effective_status_sql(now).label("shown"))
        ).all()

    assert len(rows) == len(ListingStatus) * len(ModerationStatus) * 3
    for listing, shown in rows:
        assert shown == listing_service.effective_status(listing, now)


# ───────── sayfalama ─────────


def test_pagination(client, add):
    for number in range(5):
        add(f"listing {number}", days=number + 1)

    first = search(client, pageSize=2)
    last = search(client, pageSize=2, page=3)
    beyond = search(client, pageSize=2, page=4)

    assert [item["title"] for item in first["items"]] == ["listing 0", "listing 1"]
    assert {key: first[key] for key in ("page", "pageSize", "totalItems")} == {
        "page": 1,
        "pageSize": 2,
        "totalItems": 5,
    }
    assert [item["title"] for item in last["items"]] == ["listing 4"]
    assert beyond["items"] == [] and beyond["totalItems"] == 5


def test_pagination_is_stable_for_equal_start_times(client, add):
    expected = sorted(add("same time") for _ in range(5))

    seen = [search(client, pageSize=1, page=page)["items"][0]["id"] for page in range(1, 6)]

    assert sorted(seen) == expected


def test_pagination_counts_only_matches(client, add):
    add("near")
    add("far", location=MODA)

    assert search(client, **POINT, radiusKm=10, pageSize=1)["totalItems"] == 1


def test_pagination_huge_page_number(client, add):
    add("hike")

    assert search(client, page=10**30)["items"] == []


# ───────── 422 ─────────


def test_422_incomplete_point(client):
    rejected(client, "lng", lat=41)
    rejected(client, "lat", lng=29)
    rejected(client, "radiusKm", radiusKm=5)
    rejected(client, "lng", lat=41, radiusKm=5)
    rejected(client, "lat", lng=29, radiusKm=5)


def test_422_status_without_organizer_me(client, organizer):
    rejected(client, "status", status="open")
    rejected(client, "status", status="open", headers=organizer)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("q", "x" * 101),
        ("category.0", "hiking"),
        ("from", "2026-11-28T09:00:00"),  # offset yok
        ("to", "2026-11-28"),
        ("to", "yesterday"),
        ("from", "0001-01-01T00:00:00+03:00"),  # UTC'ye çevrilemez
        ("to", "9999-12-31T23:59:59-03:00"),
        ("freeOnly", "perhaps"),
        ("maxCost", -1),
        ("maxCost", "nan"),
        ("maxCost", "inf"),
        ("clubId", "x"),
        ("organizer", "you"),
        ("page", 0),
        ("pageSize", 0),
        ("pageSize", 101),
    ],
)
def test_422_invalid_parameter(client, field, value):
    rejected(client, field, **{field.removesuffix(".0"): value})


def test_422_invalid_list_items(client):
    rejected(client, "difficulty.1", difficulty=["beginner", "expert"])


def test_422_invalid_point(client):
    for lat, lng, radius, field in (
        (91, 29, 5, "lat"),
        (41, -181, 5, "lng"),
        ("nan", 29, 5, "lat"),
        (41, 29, 0.5, "radiusKm"),
        (41, 29, 101, "radiusKm"),
        (41, 29, "nan", "radiusKm"),
    ):
        rejected(client, field, lat=lat, lng=lng, radiusKm=radius)


def test_listing_paths_are_not_shadowed(client, add):
    assert client.get(f"{API}/listings/{add('hike')}").status_code == 200
