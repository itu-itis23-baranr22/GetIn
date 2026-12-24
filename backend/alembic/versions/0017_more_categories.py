"""Yeni sabit kategoriler (#56, FR-04)

`categories` tablosuna 8 kategori eklenir: language_exchange, study_group, cinema, museums,
food, photography, volunteering, other. Liste hâlâ sabittir (FR-04 "predefined"); serbest metin
kategori yoktur. Ekleme 0002_listings'teki gibi `bulk_insert` ile ve aynı sabit kimlikle yapılır
(id = uuid5(CATEGORY_NAMESPACE, key)).

`downgrade` yalnızca bu 8 kategoriyi siler. Bu kategorilerden birini kullanan ilan veya ilgi
alanı varsa hiçbir şeyi silmeden durur: `listings.category_id` ve `user_interests.category_id`
yabancı anahtarları silmeye izin vermez (0002'de ON DELETE yok, 0009'da RESTRICT) ve kullanıcı
verisi sessizce değiştirilmemeli. Kategorilerin embedding'leri (#35) türetilmiş veridir; birlikte
silinir.

Revision ID: 0017_more_categories
Revises: 0016_moderation_recheck
Create Date: 2026-12-23
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0017_more_categories"
down_revision: str | None = "0016_moderation_recheck"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# app.models.category.CATEGORY_NAMESPACE ile aynı olmalı (id = uuid5(namespace, key)).
CATEGORY_NAMESPACE = uuid.UUID("6f1c2a8e-5d4b-4c3a-9e2f-1a0b9c8d7e6f")

# app.recommendations.default_categories.DEFAULT_CATEGORIES'in bu migration'da eklenen kısmı.
# Migration'lar uygulama koduna bağlı kalmasın diye kopyalandı.
CATEGORIES = [
    (
        "language_exchange",
        "Language exchange",
        "meeting to practise speaking a foreign language with native speakers",
    ),
    ("study_group", "Study groups", "studying together for courses and exams"),
    ("cinema", "Cinema", "watching films together at a cinema or a screening"),
    ("museums", "Museums & culture", "visiting museums, exhibitions and cultural sites"),
    ("food", "Food & cafés", "trying restaurants, street food and cafés together"),
    ("photography", "Photography", "photo walks and shooting photos outdoors"),
    ("volunteering", "Volunteering", "helping out at charity, community and clean-up events"),
    ("other", "Other", "any other activity; details are in the listing title and description"),
]
IDS = [uuid.uuid5(CATEGORY_NAMESPACE, key) for key, _, _ in CATEGORIES]

categories = sa.table(
    "categories",
    sa.column("id", sa.Uuid()),
    sa.column("key", sa.String(40)),
    sa.column("name", sa.String(60)),
    sa.column("description", sa.String(200)),
)


def upgrade() -> None:
    op.bulk_insert(
        categories,
        [
            {"id": category_id, "key": key, "name": name, "description": description}
            for category_id, (key, name, description) in zip(IDS, CATEGORIES, strict=True)
        ],
    )


def _count(connection, table: str) -> int:
    rows = sa.table(table, sa.column("category_id", sa.Uuid()))
    return connection.execute(
        sa.select(sa.func.count()).select_from(rows).where(rows.c.category_id.in_(IDS))
    ).scalar_one()


def downgrade() -> None:
    connection = op.get_bind()
    used = {table: _count(connection, table) for table in ("listings", "user_interests")}
    if any(used.values()):
        raise RuntimeError(
            "Cannot remove the categories of 0017: they are still used "
            f"({used['listings']} listing(s), {used['user_interests']} interest(s)). "
            "Move them to another category first; nothing was deleted."
        )
    embeddings = sa.table("category_embeddings", sa.column("category_id", sa.Uuid()))
    op.execute(embeddings.delete().where(embeddings.c.category_id.in_(IDS)))
    op.execute(categories.delete().where(categories.c.id.in_(IDS)))
