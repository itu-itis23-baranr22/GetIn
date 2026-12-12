"""İlan tabloları: categories (sabit liste), universities, listings (#28)

Revision ID: 0002_listings
Revises: 0001_auth_tables
Create Date: 2026-11-25
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002_listings"
down_revision: str | None = "0001_auth_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# app.models.category.CATEGORY_NAMESPACE ile aynı olmalı (id = uuid5(namespace, key)).
CATEGORY_NAMESPACE = uuid.UUID("6f1c2a8e-5d4b-4c3a-9e2f-1a0b9c8d7e6f")

# app.recommendations.default_categories.DEFAULT_CATEGORIES ile aynı liste (FR-04).
# Migration'lar uygulama koduna bağlı kalmasın diye kopyalandı.
CATEGORIES = [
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
        sa.Column("key", sa.String(40), nullable=False),
        sa.Column("name", sa.String(60), nullable=False),
        sa.Column("description", sa.String(200), nullable=False),
        sa.UniqueConstraint("key", name="uq_categories_key"),
    )
    op.bulk_insert(
        categories,
        [
            {
                "id": uuid.uuid5(CATEGORY_NAMESPACE, key),
                "key": key,
                "name": name,
                "description": description,
            }
            for key, name, description in CATEGORIES
        ],
    )

    op.create_table(
        "universities",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.UniqueConstraint("name", name="uq_universities_name"),
    )

    op.create_table(
        "listings",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "organizer_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE", name="fk_listings_organizer_id"),
            nullable=False,
        ),
        sa.Column(
            "category_id",
            sa.Uuid(),
            sa.ForeignKey("categories.id", name="fk_listings_category_id"),
            nullable=False,
        ),
        sa.Column("title", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("requirements", sa.String(500), nullable=True),
        sa.Column("start_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column("difficulty", sa.String(20), nullable=False),
        sa.Column("location_lat", sa.Float(), nullable=False),
        sa.Column("location_lng", sa.Float(), nullable=False),
        sa.Column("location_address", sa.String(200), nullable=False),
        sa.Column("area_district", sa.String(60), nullable=False),
        sa.Column("area_city", sa.String(60), nullable=False),
        sa.Column("area_center_lat", sa.Float(), nullable=False),
        sa.Column("area_center_lng", sa.Float(), nullable=False),
        sa.Column("cost_type", sa.String(20), nullable=False),
        sa.Column("cost_amount", sa.Numeric(10, 2), nullable=True),
        sa.Column("join_mode", sa.String(20), nullable=False),
        sa.Column("audience", sa.String(20), nullable=False),
        sa.Column(
            "restricted_university_id",
            sa.Uuid(),
            sa.ForeignKey("universities.id", name="fk_listings_restricted_university_id"),
            nullable=True,
        ),
        sa.Column("club_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("moderation_status", sa.String(20), nullable=False),
        sa.Column("cancel_reason", sa.String(300), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.CheckConstraint("capacity >= 2", name="ck_listings_capacity"),
        sa.CheckConstraint("duration_minutes >= 15", name="ck_listings_duration"),
        sa.CheckConstraint(
            "(cost_type = 'free' AND cost_amount IS NULL) "
            "OR (cost_type = 'estimated' AND cost_amount IS NOT NULL AND cost_amount >= 0)",
            name="ck_listings_cost",
        ),
        sa.CheckConstraint(
            "(audience = 'one_university') = (restricted_university_id IS NOT NULL)",
            name="ck_listings_university",
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'under_review', 'open', 'full', 'started', 'completed', "
            "'cancelled')",
            name="ck_listings_status",
        ),
        sa.CheckConstraint(
            "moderation_status IN ('visible', 'under_review', 'removed')",
            name="ck_listings_moderation_status",
        ),
        sa.CheckConstraint(
            "join_mode IN ('approval_required', 'open')", name="ck_listings_join_mode"
        ),
        sa.CheckConstraint(
            "audience IN ('everyone', 'verified_students', 'one_university', 'club_members')",
            name="ck_listings_audience",
        ),
        sa.CheckConstraint(
            "difficulty IN ('beginner', 'intermediate', 'advanced')",
            name="ck_listings_difficulty",
        ),
        sa.CheckConstraint("cost_type IN ('free', 'estimated')", name="ck_listings_cost_type"),
    )
    op.create_index("ix_listings_status_start_time", "listings", ["status", "start_time"])
    op.create_index(
        "ix_listings_organizer_id_created_at", "listings", ["organizer_id", "created_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_listings_organizer_id_created_at", table_name="listings")
    op.drop_index("ix_listings_status_start_time", table_name="listings")
    op.drop_table("listings")
    op.drop_table("universities")
    op.drop_table("categories")
