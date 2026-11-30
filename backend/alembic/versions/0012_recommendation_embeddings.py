"""Öneriler için ilan ve kategori embedding'leri: listing_embeddings, category_embeddings (#35)

PostgreSQL'de pgvector eklentisi kurulur ve vektörler `vector(768)` olarak saklanır (Neon
destekler). SQLite'ta (testler) aynı sütun metindir (JSON); bkz. app.models.types.EmbeddingVector.

Revision ID: 0012_recommendation_embeddings
Revises: 0011_listing_parse_requests
Create Date: 2026-11-29
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0012_recommendation_embeddings"
down_revision: str | None = "0011_listing_parse_requests"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DIMENSIONS = 768


def _vector() -> sa.types.TypeEngine:
    if op.get_bind().dialect.name == "postgresql":
        from pgvector.sqlalchemy import Vector

        return Vector(DIMENSIONS)
    return sa.Text()


def upgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "listing_embeddings",
        sa.Column(
            "listing_id",
            sa.Uuid(),
            sa.ForeignKey(
                "listings.id", ondelete="CASCADE", name="fk_listing_embeddings_listing_id"
            ),
            primary_key=True,
        ),
        sa.Column("embedding", _vector(), nullable=False),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("text_hash", sa.String(64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "category_embeddings",
        sa.Column(
            "category_id",
            sa.Uuid(),
            sa.ForeignKey(
                "categories.id", ondelete="CASCADE", name="fk_category_embeddings_category_id"
            ),
            primary_key=True,
        ),
        sa.Column("embedding", _vector(), nullable=False),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    # Eklenti kaldırılmaz: başka şemalar ve veritabanı nesneleri de kullanıyor olabilir.
    op.drop_table("category_embeddings")
    op.drop_table("listing_embeddings")
