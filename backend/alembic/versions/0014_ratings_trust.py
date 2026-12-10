"""Yoklama, puanlar, engelleme ve no-show itirazları (WBS-11.1, #49; FR-33 – FR-38, FR-54, FR-57)

* Yeni tablolar: `attendance`, `ratings`, `blocks`, `no_show_disputes`.
* `listings.late_cancellation`: organizatörün geç iptali (FR-37.2). Eski iptallerde bilinmez,
  false kalır.
* `join_requests.last_minute_cancelled_at`: "Often cancels" rozeti son 90 güne bakar (FR-54).
  Mevcut son dakika iptallerine en iyi tahmin olarak `updated_at` yazılır.
* `moderation_cases`: no-show itirazları kuyruğa `no_show_dispute` türüyle girer; karar
  `accept` olabilir. CHECK kısıtları yalnızca PostgreSQL'de değişir: SQLite'ta (yalnızca
  testler) kısıtı değiştirmek tabloyu yeniden kurmayı gerektirir ve bu, şikayetleri (CASCADE)
  siler. Testlerde tablolar modellerden kurulduğu için kısıtlar orada günceldir.

Revision ID: 0014_ratings_trust
Revises: 0013_club_memberships
Create Date: 2026-12-04
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0014_ratings_trust"
down_revision: str | None = "0013_club_memberships"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_KINDS = ("flagged_content", "report", "club_request")
NEW_KINDS = (*OLD_KINDS, "no_show_dispute")
OLD_CONTENT_TYPES = ("listing", "message", "bio", "user", "club")
NEW_CONTENT_TYPES = (*OLD_CONTENT_TYPES, "no_show")
OLD_DECISIONS = ("restore", "remove", "approve", "reject", "suspend", "ban")
NEW_DECISIONS = ("restore", "remove", "approve", "reject", "accept", "suspend", "ban")


def _is_sqlite() -> bool:
    return op.get_bind().dialect.name == "sqlite"


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def _moderation_checks(kinds, content_types, decisions) -> None:
    for name in (
        "ck_moderation_cases_kind",
        "ck_moderation_cases_content_type",
        "ck_moderation_cases_decision",
    ):
        op.drop_constraint(name, "moderation_cases", type_="check")
    op.create_check_constraint("ck_moderation_cases_kind", "moderation_cases", _in("kind", kinds))
    op.create_check_constraint(
        "ck_moderation_cases_content_type",
        "moderation_cases",
        _in("content_type", content_types),
    )
    op.create_check_constraint(
        "ck_moderation_cases_decision",
        "moderation_cases",
        f"decision IS NULL OR {_in('decision', decisions)}",
    )


def _drop_column(table: str, column: str) -> None:
    if _is_sqlite():
        # SQLite 3.35+ sütunu yerinde siler; batch modu tabloyu yeniden kurar ve bağlı satırları
        # (CASCADE) silerdi.
        op.execute(f"ALTER TABLE {table} DROP COLUMN {column}")
    else:
        op.drop_column(table, column)


def upgrade() -> None:
    op.create_table(
        "attendance",
        sa.Column(
            "listing_id",
            sa.Uuid(),
            sa.ForeignKey("listings.id", ondelete="CASCADE", name="fk_attendance_listing_id"),
            primary_key=True,
        ),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE", name="fk_attendance_user_id"),
            primary_key=True,
        ),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("marked_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('attended', 'no_show')", name="ck_attendance_status"),
    )
    op.create_index("ix_attendance_user_id", "attendance", ["user_id"])

    op.create_table(
        "ratings",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "listing_id",
            sa.Uuid(),
            sa.ForeignKey("listings.id", ondelete="CASCADE", name="fk_ratings_listing_id"),
            nullable=False,
        ),
        sa.Column(
            "rater_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL", name="fk_ratings_rater_id"),
            nullable=True,
        ),
        sa.Column(
            "ratee_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE", name="fk_ratings_ratee_id"),
            nullable=False,
        ),
        sa.Column("stars", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("stars BETWEEN 1 AND 5", name="ck_ratings_stars"),
        sa.CheckConstraint("rater_id IS NULL OR rater_id <> ratee_id", name="ck_ratings_not_self"),
        sa.UniqueConstraint("listing_id", "rater_id", "ratee_id", name="uq_ratings_listing_rater"),
    )
    op.create_index("ix_ratings_ratee_id", "ratings", ["ratee_id"])
    op.create_index("ix_ratings_rater_id", "ratings", ["rater_id"])

    op.create_table(
        "blocks",
        sa.Column(
            "blocker_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE", name="fk_blocks_blocker_id"),
            primary_key=True,
        ),
        sa.Column(
            "blocked_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE", name="fk_blocks_blocked_id"),
            primary_key=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("blocker_id <> blocked_id", name="ck_blocks_not_self"),
    )
    op.create_index("ix_blocks_blocked_id", "blocks", ["blocked_id"])

    op.create_table(
        "no_show_disputes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "listing_id",
            sa.Uuid(),
            sa.ForeignKey("listings.id", ondelete="CASCADE", name="fk_no_show_disputes_listing_id"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE", name="fk_no_show_disputes_user_id"),
            nullable=False,
        ),
        sa.Column("explanation", sa.String(500), nullable=False),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "decided_by_id",
            sa.Uuid(),
            sa.ForeignKey(
                "users.id", ondelete="SET NULL", name="fk_no_show_disputes_decided_by_id"
            ),
            nullable=True,
        ),
        sa.Column("decision_reason", sa.String(500), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending', 'accepted', 'rejected')", name="ck_no_show_disputes_status"
        ),
        sa.UniqueConstraint("listing_id", "user_id", name="uq_no_show_disputes_listing_user"),
    )
    op.create_index("ix_no_show_disputes_user_id", "no_show_disputes", ["user_id"])

    op.add_column(
        "listings",
        sa.Column("late_cancellation", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "join_requests",
        sa.Column("last_minute_cancelled_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute(
        "UPDATE join_requests SET last_minute_cancelled_at = updated_at "
        "WHERE last_minute_cancellation" + (" = 1" if _is_sqlite() else "")
    )

    if not _is_sqlite():
        _moderation_checks(NEW_KINDS, NEW_CONTENT_TYPES, NEW_DECISIONS)


def downgrade() -> None:
    # İtiraz kayıtları eski kısıtlara uymaz ve itirazlar tablosuyla birlikte gider.
    op.execute("DELETE FROM moderation_cases WHERE kind = 'no_show_dispute'")
    if not _is_sqlite():
        _moderation_checks(OLD_KINDS, OLD_CONTENT_TYPES, OLD_DECISIONS)
    _drop_column("join_requests", "last_minute_cancelled_at")
    _drop_column("listings", "late_cancellation")
    op.drop_table("no_show_disputes")
    op.drop_table("blocks")
    op.drop_table("ratings")
    op.drop_table("attendance")
