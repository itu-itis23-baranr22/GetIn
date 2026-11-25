"""Profil ve ilgi alanları: categories, user_interests, users.photo_url/bio/bio_status (#25)

Revision ID: 0002_profiles
Revises: 0001_auth_tables
Create Date: 2026-11-25
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002_profiles"
down_revision: str | None = "0001_auth_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# app.models.category.CATEGORY_ID_NAMESPACE ile aynı. Migration uygulama kodunu import etmez;
# liste ve kimlikler bu dosyada sabittir (tests/backend/migrations ikisinin eşitliğini denetler).
_CATEGORY_ID_NAMESPACE = uuid.UUID("615ff77a-20af-4fe0-b8e6-d6231c1fa382")

# app/recommendations/default_categories.py'nin 2026-11-25 hali: (slug, ad, açıklama).
_CATEGORIES = [
    ("hiking", "Hiking", "walking on nature trails, in forests and mountains"),
    ("camping", "Camping", "staying overnight outdoors in tents"),
    ("cycling", "Cycling", "road and mountain bike rides"),
    ("climbing", "Climbing", "indoor bouldering and outdoor rock climbing"),
    (
        "city_walks",
        "City walks",
        "guided or relaxed walks through city streets and historic districts",
    ),
    ("board_games", "Board games", "board, card and strategy games played at a table"),
    (
        "laser_tag",
        "Laser tag & paintball",
        "team games with infrared guns or paintball markers, in an arena or outdoors",
    ),
    ("concert", "Concerts", "going to live music performances together"),
    ("trips", "Trips", "weekend and day trips to other cities and towns"),
    (
        "sports",
        "Sports",
        "team sports and running, such as football, basketball, volleyball and running groups",
    ),
]


def upgrade() -> None:
    categories = op.create_table(
        "categories",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("slug", sa.String(50), nullable=False),
        sa.Column("name", sa.String(60), nullable=False),
        sa.Column("description", sa.String(300), nullable=False),
        sa.UniqueConstraint("slug", name="uq_categories_slug"),
    )
    op.bulk_insert(
        categories,
        [
            {
                "id": uuid.uuid5(_CATEGORY_ID_NAMESPACE, slug),
                "slug": slug,
                "name": name,
                "description": description,
            }
            for slug, name, description in _CATEGORIES
        ],
    )

    op.create_table(
        "user_interests",
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE", name="fk_user_interests_user_id"),
            primary_key=True,
        ),
        sa.Column(
            "category_id",
            sa.Uuid(),
            sa.ForeignKey(
                "categories.id", ondelete="RESTRICT", name="fk_user_interests_category_id"
            ),
            primary_key=True,
        ),
        sa.Column("experience_level", sa.String(20), nullable=False),
        sa.CheckConstraint(
            "experience_level IN ('beginner', 'intermediate', 'advanced')",
            name="ck_user_interests_experience_level",
        ),
    )
    op.create_index("ix_user_interests_category_id", "user_interests", ["category_id"])

    op.add_column("users", sa.Column("photo_url", sa.String(2083), nullable=True))
    op.add_column("users", sa.Column("bio", sa.String(500), nullable=True))
    # Kısıt sütuna bağlı: ADD COLUMN ile eklenebiliyor (SQLite tablo-düzeyi kısıt eklemez).
    op.add_column(
        "users",
        sa.Column(
            "bio_status",
            sa.String(20),
            sa.CheckConstraint(
                "bio_status IN ('visible', 'under_review', 'removed')", name="ck_users_bio_status"
            ),
            nullable=False,
            server_default="visible",
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "bio_status")
    op.drop_column("users", "bio")
    op.drop_column("users", "photo_url")
    op.drop_index("ix_user_interests_category_id", table_name="user_interests")
    op.drop_table("user_interests")
    op.drop_table("categories")
