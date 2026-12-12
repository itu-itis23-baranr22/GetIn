"""Hesap silme: users.deleted_at (#25, US-06)

Revision ID: 0005_account_deletion
Revises: 0004_participation
Create Date: 2026-11-25
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005_account_deletion"
down_revision: str | None = "0004_participation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Batch modu: SQLite'ta da ileri-geri çalışsın (PostgreSQL'de normal ALTER TABLE).
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.drop_column("deleted_at")
