"""Kulüp üyelik istekleri ve listings.club_id yabancı anahtarı (WBS-7.1, #40; FR-15 – FR-17)

`listings.club_id` şimdiye kadar hep boştu (kulüp etkinliği yayımlanamıyordu), bu yüzden yabancı
anahtar mevcut veriyi etkilemez. SQLite'ta (yalnızca testler) yabancı anahtar eklenmez: tabloyu
yeniden kurmak gerekir ve bu, ilana bağlı satırları (CASCADE) siler.

Revision ID: 0013_club_memberships
Revises: 0012_recommendation_embeddings
Create Date: 2026-11-30
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0013_club_memberships"
down_revision: str | None = "0012_recommendation_embeddings"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _is_sqlite() -> bool:
    return op.get_bind().dialect.name == "sqlite"


def upgrade() -> None:
    op.create_table(
        "club_membership_requests",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "club_id",
            sa.Uuid(),
            sa.ForeignKey(
                "clubs.id", ondelete="CASCADE", name="fk_club_membership_requests_club_id"
            ),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey(
                "users.id", ondelete="CASCADE", name="fk_club_membership_requests_user_id"
            ),
            nullable=False,
        ),
        sa.Column("message", sa.String(300), nullable=True),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending', 'accepted', 'rejected')",
            name="ck_club_membership_requests_status",
        ),
    )
    op.create_index(
        "uq_club_membership_requests_pending",
        "club_membership_requests",
        ["club_id", "user_id"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
        sqlite_where=sa.text("status = 'pending'"),
    )
    op.create_index(
        "ix_club_membership_requests_club_id",
        "club_membership_requests",
        ["club_id", "status", "created_at"],
    )
    op.create_index("ix_club_membership_requests_user_id", "club_membership_requests", ["user_id"])
    op.create_index("ix_listings_club_id_start_time", "listings", ["club_id", "start_time"])
    if not _is_sqlite():
        op.create_foreign_key("fk_listings_club_id", "listings", "clubs", ["club_id"], ["id"])


def downgrade() -> None:
    if not _is_sqlite():
        op.drop_constraint("fk_listings_club_id", "listings", type_="foreignkey")
    op.drop_index("ix_listings_club_id_start_time", table_name="listings")
    op.drop_table("club_membership_requests")
