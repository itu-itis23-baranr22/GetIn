"""Moderasyon kuyruğu, şikayetler, anahtar kelimeler, işlem kaydı, askıya alma ve kulüp
başvuruları (#51)

Revision ID: 0008_moderation
Revises: 0007_board_messages
Create Date: 2026-11-25
"""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa

from alembic import op

revision: str = "0008_moderation"
down_revision: str | None = "0007_board_messages"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


CASE_KINDS = ("flagged_content", "report", "club_request")
CONTENT_TYPES = ("listing", "message", "bio", "user", "club")
CASE_DECISIONS = ("restore", "remove", "approve", "reject", "suspend", "ban")

AUDIT_ACTIONS = (
    "restore",
    "remove",
    "suspend",
    "ban",
    "reinstate",
    "club_approve",
    "club_reject",
    "dispute_accept",
    "dispute_reject",
    "domain_add",
    "domain_remove",
    "keyword_add",
    "keyword_remove",
)


def upgrade() -> None:
    # Kulüpler (FR-14, FR-51). Üyelik istekleri ve resmi etkinlikler #40'ta eklenecek.
    op.create_table(
        "clubs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("name_key", sa.String(100), nullable=False),
        sa.Column(
            "university_id",
            sa.Uuid(),
            sa.ForeignKey("universities.id", name="fk_clubs_university_id"),
            nullable=False,
        ),
        sa.Column("description", sa.String(2000), nullable=False),
        sa.Column("logo_url", sa.String(500), nullable=True),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column(
            "requested_by_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL", name="fk_clubs_requested_by_id"),
            nullable=True,
        ),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('pending', 'active', 'rejected')", name="ck_clubs_status"),
    )
    op.create_index("ix_clubs_university_id_status", "clubs", ["university_id", "status"])
    open_statuses = sa.text("status IN ('pending', 'active')")
    op.create_index(
        "uq_clubs_university_id_name_key",
        "clubs",
        ["university_id", "name_key"],
        unique=True,
        postgresql_where=open_statuses,
        sqlite_where=open_statuses,
    )
    op.create_table(
        "club_members",
        sa.Column(
            "club_id",
            sa.Uuid(),
            sa.ForeignKey("clubs.id", ondelete="CASCADE", name="fk_club_members_club_id"),
            primary_key=True,
        ),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE", name="fk_club_members_user_id"),
            primary_key=True,
        ),
        sa.Column("role", sa.String(10), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("role IN ('admin', 'member')", name="ck_club_members_role"),
    )
    op.create_index("ix_club_members_user_id", "club_members", ["user_id"])

    op.create_table(
        "moderation_cases",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("content_type", sa.String(20), nullable=False),
        sa.Column("content_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.String(40), nullable=False),
        sa.Column("source", sa.String(20), nullable=False),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("decision", sa.String(10), nullable=True),
        sa.Column("decision_reason", sa.String(500), nullable=True),
        sa.Column(
            "decided_by_id",
            sa.Uuid(),
            sa.ForeignKey(
                "users.id", ondelete="SET NULL", name="fk_moderation_cases_decided_by_id"
            ),
            nullable=True,
        ),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(_in("kind", CASE_KINDS), name="ck_moderation_cases_kind"),
        sa.CheckConstraint(
            _in("content_type", CONTENT_TYPES), name="ck_moderation_cases_content_type"
        ),
        sa.CheckConstraint(_in("status", ("open", "resolved")), name="ck_moderation_cases_status"),
        sa.CheckConstraint(
            f"decision IS NULL OR {_in('decision', CASE_DECISIONS)}",
            name="ck_moderation_cases_decision",
        ),
    )
    op.create_index(
        "ix_moderation_cases_status_created_at", "moderation_cases", ["status", "created_at"]
    )
    op.create_index(
        "ix_moderation_cases_content", "moderation_cases", ["content_type", "content_id", "status"]
    )

    op.create_table(
        "reports",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "case_id",
            sa.Uuid(),
            sa.ForeignKey("moderation_cases.id", ondelete="CASCADE", name="fk_reports_case_id"),
            nullable=False,
        ),
        sa.Column(
            "reporter_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL", name="fk_reports_reporter_id"),
            nullable=True,
        ),
        sa.Column("target_type", sa.String(10), nullable=False),
        sa.Column("target_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.String(20), nullable=False),
        sa.Column("comment", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            _in("target_type", ("listing", "message", "user")), name="ck_reports_target_type"
        ),
        sa.CheckConstraint(
            _in("reason", ("spam", "harassment", "unsafe_behaviour", "fake_listing", "other")),
            name="ck_reports_reason",
        ),
        sa.UniqueConstraint("case_id", "reporter_id", name="uq_reports_case_reporter"),
    )

    keywords = op.create_table(
        "moderation_keywords",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("keyword", sa.String(100), nullable=False),
        sa.Column("normalized", sa.String(100), nullable=False),
        sa.Column("category", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("normalized", name="uq_moderation_keywords_normalized"),
        sa.CheckConstraint(
            _in("category", ("spam", "harassment_or_hate", "sexual", "dangerous")),
            name="ck_moderation_keywords_category",
        ),
    )
    # Başlangıç listesi: migration anındaki app.moderation.default_keywords. Sonrasını
    # moderatörler panelden yönetir (FR-46).
    from app.moderation.default_keywords import DEFAULT_KEYWORDS
    from app.moderation.text import normalize

    now = datetime.now(UTC)
    rows, seen = [], set()
    for kw in DEFAULT_KEYWORDS:
        key = normalize(kw.text)
        if key and key not in seen:
            seen.add(key)
            rows.append(
                {
                    "id": uuid.uuid4(),
                    "keyword": kw.text,
                    "normalized": key,
                    "category": kw.category.value,
                    "created_at": now,
                }
            )
    op.bulk_insert(keywords, rows)

    op.create_table(
        "moderator_actions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "moderator_id",
            sa.Uuid(),
            sa.ForeignKey(
                "users.id", ondelete="SET NULL", name="fk_moderator_actions_moderator_id"
            ),
            nullable=True,
        ),
        sa.Column("action", sa.String(20), nullable=False),
        sa.Column("target_type", sa.String(20), nullable=False),
        sa.Column("target_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(_in("action", AUDIT_ACTIONS), name="ck_moderator_actions_action"),
    )
    op.create_index("ix_moderator_actions_created_at", "moderator_actions", ["created_at"])

    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("suspended_until", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("banned_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("suspension_reason", sa.String(500), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.drop_column("suspension_reason")
        batch.drop_column("banned_at")
        batch.drop_column("suspended_until")
    op.drop_index("ix_moderator_actions_created_at", table_name="moderator_actions")
    op.drop_table("moderator_actions")
    op.drop_table("moderation_keywords")
    op.drop_table("reports")
    op.drop_index("ix_moderation_cases_content", table_name="moderation_cases")
    op.drop_index("ix_moderation_cases_status_created_at", table_name="moderation_cases")
    op.drop_table("moderation_cases")
    op.drop_index("ix_club_members_user_id", table_name="club_members")
    op.drop_table("club_members")
    op.drop_index("uq_clubs_university_id_name_key", table_name="clubs")
    op.drop_index("ix_clubs_university_id_status", table_name="clubs")
    op.drop_table("clubs")
