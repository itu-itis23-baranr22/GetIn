"""Katılım istekleri ve bekleme listesi (#34)

Revision ID: 0004_participation
Revises: 0003_student_verification
Create Date: 2026-11-25
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004_participation"
down_revision: str | None = "0003_student_verification"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "listings", sa.Column("schedule_changed_at", sa.DateTime(timezone=True), nullable=True)
    )

    op.create_table(
        "join_requests",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "listing_id",
            sa.Uuid(),
            sa.ForeignKey("listings.id", ondelete="CASCADE", name="fk_join_requests_listing_id"),
            nullable=False,
        ),
        sa.Column(
            "applicant_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE", name="fk_join_requests_applicant_id"),
            nullable=False,
        ),
        sa.Column("message", sa.String(300), nullable=True),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("promoted_from_waitlist", sa.Boolean(), nullable=False),
        sa.Column("offered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("offer_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_minute_cancellation", sa.Boolean(), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reason", sa.String(300), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint(
            "listing_id", "applicant_id", name="uq_join_requests_listing_applicant"
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'waitlisted', 'offered', 'rejected', 'expired', "
            "'withdrawn', 'removed')",
            name="ck_join_requests_status",
        ),
        sa.CheckConstraint(
            "(status = 'offered') = (offer_expires_at IS NOT NULL)", name="ck_join_requests_offer"
        ),
    )
    op.create_index(
        "ix_join_requests_listing_id_status_requested_at",
        "join_requests",
        ["listing_id", "status", "requested_at"],
    )
    op.create_index(
        "ix_join_requests_applicant_id_requested_at",
        "join_requests",
        ["applicant_id", "requested_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_join_requests_applicant_id_requested_at", table_name="join_requests")
    op.drop_index("ix_join_requests_listing_id_status_requested_at", table_name="join_requests")
    op.drop_table("join_requests")
    op.drop_column("listings", "schedule_changed_at")
