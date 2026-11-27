"""İlan mesaj panosu (#45)

Revision ID: 0006_board_messages
Revises: 0005_notifications
Create Date: 2026-11-25
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006_board_messages"
down_revision: str | None = "0005_notifications"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "board_messages",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "listing_id",
            sa.Uuid(),
            sa.ForeignKey("listings.id", ondelete="CASCADE", name="fk_board_messages_listing_id"),
            nullable=False,
        ),
        sa.Column(
            "author_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL", name="fk_board_messages_author_id"),
            nullable=True,
        ),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("moderation_status", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "moderation_status IN ('visible', 'under_review', 'removed')",
            name="ck_board_messages_moderation_status",
        ),
    )
    op.create_index(
        "ix_board_messages_listing_id_created_at", "board_messages", ["listing_id", "created_at"]
    )
    op.create_index(
        "ix_board_messages_listing_id_updated_at", "board_messages", ["listing_id", "updated_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_board_messages_listing_id_updated_at", table_name="board_messages")
    op.drop_index("ix_board_messages_listing_id_created_at", table_name="board_messages")
    op.drop_table("board_messages")
