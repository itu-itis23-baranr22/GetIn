"""Açıklamadan ilan formu doldurma isteklerinin günlük sayımı: listing_parse_requests (#48)

Yalnızca isteğin zamanı tutulur (NFR-15.2, günde 20 istek); açıklama metni saklanmaz.

Revision ID: 0011_listing_parse_requests
Revises: 0010_notification_actor
Create Date: 2026-11-29
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0011_listing_parse_requests"
down_revision: str | None = "0010_notification_actor"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "listing_parse_requests",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE", name="fk_listing_parse_requests_user_id"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_listing_parse_requests_user_id_created_at",
        "listing_parse_requests",
        ["user_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_listing_parse_requests_user_id_created_at", table_name="listing_parse_requests"
    )
    op.drop_table("listing_parse_requests")
