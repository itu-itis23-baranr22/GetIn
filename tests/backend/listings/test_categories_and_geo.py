"""Kategori listesi (FR-04) ve herkese açık bölgenin bulunması (FR-13)."""

import re
import uuid
from pathlib import Path

import pytest

from app.models.category import category_id_for
from app.recommendations.default_categories import DEFAULT_CATEGORIES
from app.services.geo import OTHER_AREA, resolve_public_area

from .conftest import API


def test_categories_are_listed_without_sign_in(client):
    response = client.get(f"{API}/categories")

    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == len(DEFAULT_CATEGORIES)
    assert {item["id"] for item in items} == {
        str(category_id_for(c.category_id)) for c in DEFAULT_CATEGORIES
    }
    assert [item["name"] for item in items] == sorted(item["name"] for item in items)
    assert all(item["description"] for item in items)


def test_category_ids_match_the_migration():
    """Migration 0002 aynı ad alanını kullanır; mock sunucu ve istemci fixture'ları bu
    sabit id'lere güvenebilir."""
    migration = Path(__file__).parents[3] / "backend/alembic/versions/0002_listings.py"
    source = migration.read_text(encoding="utf-8")
    namespace = re.search(r'CATEGORY_NAMESPACE = uuid.UUID\("([0-9a-f-]+)"\)', source)

    assert namespace is not None
    assert category_id_for("hiking") == uuid.uuid5(uuid.UUID(namespace.group(1)), "hiking")
    # 0002 ve 0017'deki (#56) CATEGORIES listelerinin anahtarları, öneri motorunun
    # kategorileriyle aynı olmalı.
    added = (migration.parent / "0017_more_categories.py").read_text(encoding="utf-8")
    keys = [
        key
        for text in (source, added)
        for key in re.findall(r'^\s+\(\s*"([a-z_]+)",', text.split("def upgrade")[0], re.M)
    ]
    assert sorted(keys) == sorted(c.category_id for c in DEFAULT_CATEGORIES)


@pytest.mark.parametrize(
    ("lat", "lng", "district"),
    [
        (41.1055, 29.0250, "Sarıyer"),  # İTÜ Ayazağa
        (41.1795, 28.9850, "Sarıyer"),  # Belgrad Ormanı
        (40.9820, 29.0250, "Kadıköy"),  # Moda
        (41.0370, 28.9850, "Beyoğlu"),  # Taksim
        (41.0255, 29.0150, "Üsküdar"),
        (40.8780, 29.2600, "Pendik"),
    ],
)
def test_public_area_is_the_district(lat, lng, district):
    area = resolve_public_area(lat, lng)

    assert area.district == district
    assert area.city == "İstanbul"


def test_public_area_outside_istanbul_is_a_grid_cell():
    area = resolve_public_area(39.9334, 32.8597)  # Ankara

    assert area.district == OTHER_AREA
    assert (area.center_lat, area.center_lng) == (39.95, 32.85)
