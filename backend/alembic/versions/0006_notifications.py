"""Bildirimler, push token'ları ve push tercihleri (#42)

Revision ID: 0006_notifications
Revises: 0005_account_deletion
Create Date: 2026-11-25
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006_notifications"
down_revision: str | None = "0005_account_deletion"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# app.models.notification.NotificationType ile aynı liste.
NOTIFICATION_TYPES = [
    "join_request_received",
    "membership_request_received",
    "join_request_approved",
    "join_request_rejected",
    "join_request_expired",
    "join_request_waitlisted",
    "waitlist_offer",
    "waitlist_offer_expired",
    "participant_removed",
    "participant_left",
    "listing_changed",
    "listing_cancelled",
    "listing_removed",
    "new_message",
    "activity_reminder",
    "rating_window_opened",
    "marked_no_show",
    "dispute_decided",
    "club_request_decided",
    "content_under_review",
    "content_restored",
    "content_removed",
    "account_suspended",
    "account_banned",
    "account_reinstated",
]
PUSH_STATUSES = ["pending", "sent", "skipped", "failed"]


def _in(column: str, values: list[str]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def upgrade() -> None:
    op.create_table(
        "notifications",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE", name="fk_notifications_user_id"),
            nullable=False,
        ),
        sa.Column("type", sa.String(40), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("body", sa.String(500), nullable=False),
        sa.Column(
            "listing_id",
            sa.Uuid(),
            sa.ForeignKey("listings.id", ondelete="SET NULL", name="fk_notifications_listing_id"),
            nullable=True,
        ),
        sa.Column(
            "join_request_id",
            sa.Uuid(),
            sa.ForeignKey(
                "join_requests.id", ondelete="SET NULL", name="fk_notifications_join_request_id"
            ),
            nullable=True,
        ),
        sa.Column("club_id", sa.Uuid(), nullable=True),
        sa.Column("dedup_key", sa.String(200), nullable=True),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("push_status", sa.String(10), nullable=False),
        sa.Column("push_attempts", sa.Integer(), nullable=False),
        sa.Column("push_next_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.CheckConstraint(_in("type", NOTIFICATION_TYPES), name="ck_notifications_type"),
        sa.CheckConstraint(_in("push_status", PUSH_STATUSES), name="ck_notifications_push_status"),
        sa.UniqueConstraint("dedup_key", name="uq_notifications_dedup_key"),
    )
    op.create_index(
        "ix_notifications_user_id_created_at", "notifications", ["user_id", "created_at"]
    )
    op.create_index(
        "ix_notifications_push_status_next_attempt",
        "notifications",
        ["push_status", "push_next_attempt_at"],
    )

    op.create_table(
        "push_tokens",
        sa.Column("token", sa.String(200), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE", name="fk_push_tokens_user_id"),
            nullable=False,
        ),
        sa.Column("platform", sa.String(10), nullable=False),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.CheckConstraint("platform IN ('android', 'ios')", name="ck_push_tokens_platform"),
    )
    op.create_index("ix_push_tokens_user_id", "push_tokens", ["user_id"])

    op.create_table(
        "disabled_push_types",
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE", name="fk_disabled_push_types_user_id"),
            primary_key=True,
        ),
        sa.Column("type", sa.String(40), primary_key=True),
    )


def downgrade() -> None:
    op.drop_table("disabled_push_types")
    op.drop_index("ix_push_tokens_user_id", table_name="push_tokens")
    op.drop_table("push_tokens")
    op.drop_index("ix_notifications_push_status_next_attempt", table_name="notifications")
    op.drop_index("ix_notifications_user_id_created_at", table_name="notifications")
    op.drop_table("notifications")
