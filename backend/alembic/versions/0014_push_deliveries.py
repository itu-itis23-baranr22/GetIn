"""Track Expo push delivery per notification and device.

Revision ID: 0014_push_deliveries
Revises: 0013_club_memberships
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0014_push_deliveries"
down_revision: str | None = "0013_club_memberships"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "push_deliveries",
        sa.Column(
            "notification_id",
            sa.Uuid(),
            sa.ForeignKey(
                "notifications.id", ondelete="CASCADE", name="fk_push_deliveries_notification_id"
            ),
            primary_key=True,
        ),
        sa.Column("token_key", sa.String(64), primary_key=True),
        sa.Column("token_updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ticket_id", sa.String(200), nullable=True),
        sa.Column("receipt_deadline_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending', 'sent', 'skipped', 'failed')", name="ck_push_deliveries_status"
        ),
    )


def downgrade() -> None:
    op.drop_table("push_deliveries")
