"""Profil ve ilgi alanları: user_interests, users.photo_url/bio/bio_status (#25)

Kategoriler (tablo ve sabit liste) 0002_listings'te eklenir.

Revision ID: 0006_profiles
Revises: 0005_account_deletion
Create Date: 2026-11-25
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006_profiles"
down_revision: str | None = "0005_account_deletion"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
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

    # Batch modu: SQLite'ta da ileri-geri çalışsın (PostgreSQL'de normal ALTER TABLE).
    # Kısıt sütuna bağlı: SQLite'ta tablo yeniden kurulmadan ADD COLUMN ile eklenir.
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("photo_url", sa.String(2083), nullable=True))
        batch.add_column(sa.Column("bio", sa.String(500), nullable=True))
        batch.add_column(
            sa.Column(
                "bio_status",
                sa.String(20),
                sa.CheckConstraint(
                    "bio_status IN ('visible', 'under_review', 'removed')",
                    name="ck_users_bio_status",
                ),
                nullable=False,
                server_default="visible",
            )
        )


def downgrade() -> None:
    # SQLite'ta tablo yeniden kurulur ve CHECK kısıtları da kopyalanır: sütundan önce kısıt.
    with op.batch_alter_table("users") as batch:
        batch.drop_constraint("ck_users_bio_status", type_="check")
        batch.drop_column("bio_status")
        batch.drop_column("bio")
        batch.drop_column("photo_url")
    op.drop_index("ix_user_interests_category_id", table_name="user_interests")
    op.drop_table("user_interests")
