"""Okul e-postası doğrulama, şifre sıfırlama ve yasaklı adresler (#29, US-32, US-44)

Revision ID: 0003_student_verification
Revises: 0002_listings
Create Date: 2026-11-25
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_student_verification"
down_revision: str | None = "0002_listings"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# app.models.university.UNIVERSITY_NAMESPACE ile aynı olmalı (id = uuid5(namespace, key)).
UNIVERSITY_NAMESPACE = uuid.UUID("0d4f6a2c-8b1e-4f3a-a5c7-2e9d1b6f8a40")
ITU_ID = uuid.uuid5(UNIVERSITY_NAMESPACE, "itu")
ITU_NAME = "İstanbul Teknik Üniversitesi"


def upgrade() -> None:
    universities = sa.table("universities", sa.column("id", sa.Uuid()), sa.column("name"))
    op.bulk_insert(universities, [{"id": ITU_ID, "name": ITU_NAME}])

    domains = op.create_table(
        "university_domains",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("domain", sa.String(253), nullable=False),
        sa.Column(
            "university_id",
            sa.Uuid(),
            sa.ForeignKey(
                "universities.id",
                ondelete="CASCADE",
                name="fk_university_domains_university_id",
            ),
            nullable=False,
        ),
        sa.UniqueConstraint("domain", name="uq_university_domains_domain"),
    )
    op.bulk_insert(
        domains,
        [
            {
                "id": uuid.uuid5(UNIVERSITY_NAMESPACE, "itu.edu.tr"),
                "domain": "itu.edu.tr",
                "university_id": ITU_ID,
            }
        ],
    )

    # Batch modu: SQLite kısıt eklemeyi ALTER ile desteklemez, tabloyu kopyalayarak yapar;
    # PostgreSQL'de normal ALTER TABLE çalışır.
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("verified_university_id", sa.Uuid(), nullable=True))
        batch.add_column(sa.Column("student_email_hash", sa.String(64), nullable=True))
        batch.add_column(sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(
            sa.Column("sessions_valid_from", sa.DateTime(timezone=True), nullable=True)
        )
        batch.create_foreign_key(
            "fk_users_verified_university_id",
            "universities",
            ["verified_university_id"],
            ["id"],
        )
        batch.create_unique_constraint("uq_users_student_email_hash", ["student_email_hash"])

    op.create_table(
        "student_verification_requests",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey(
                "users.id", ondelete="CASCADE", name="fk_student_verification_requests_user_id"
            ),
            nullable=False,
        ),
        sa.Column(
            "university_id",
            sa.Uuid(),
            sa.ForeignKey(
                "universities.id",
                ondelete="CASCADE",
                name="fk_student_verification_requests_university_id",
            ),
            nullable=False,
        ),
        sa.Column("email", sa.String(254), nullable=True),
        sa.Column("email_hash", sa.String(64), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint("token_hash", name="uq_student_verification_requests_token_hash"),
    )
    op.create_index(
        "ix_student_verification_requests_user_id", "student_verification_requests", ["user_id"]
    )

    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE", name="fk_password_reset_tokens_user_id"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint("token_hash", name="uq_password_reset_tokens_token_hash"),
    )
    op.create_index("ix_password_reset_tokens_user_id", "password_reset_tokens", ["user_id"])

    op.create_table(
        "banned_emails",
        sa.Column("email_hash", sa.String(64), primary_key=True),
        sa.Column(
            "banned_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )


def downgrade() -> None:
    op.drop_table("banned_emails")
    op.drop_index("ix_password_reset_tokens_user_id", table_name="password_reset_tokens")
    op.drop_table("password_reset_tokens")
    op.drop_index(
        "ix_student_verification_requests_user_id", table_name="student_verification_requests"
    )
    op.drop_table("student_verification_requests")
    with op.batch_alter_table("users") as batch:
        batch.drop_constraint("uq_users_student_email_hash", type_="unique")
        batch.drop_constraint("fk_users_verified_university_id", type_="foreignkey")
        batch.drop_column("sessions_valid_from")
        batch.drop_column("verified_at")
        batch.drop_column("student_email_hash")
        batch.drop_column("verified_university_id")
    op.drop_table("university_domains")
    op.execute(sa.text("DELETE FROM universities WHERE id = :id").bindparams(id=ITU_ID))
