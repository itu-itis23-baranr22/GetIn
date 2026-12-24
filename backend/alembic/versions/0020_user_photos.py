"""Yüklenen profil fotoğrafları: user_photos (#167)

Fotoğraf 256x256, metadata'sız JPEG olarak veritabanında tutulur (Render diski kalıcı değil,
ayrı bir depolama servisi yok). Kullanıcı başına tek satır; kullanıcı satırı silinirse fotoğraf
da silinir (hesap silme fotoğrafı ayrıca siler, satır kalır: services/account_service.py).
`users.photo_url` (eski usul adres) geçiş dönemi için kalır.

`downgrade` tabloyu ve içindeki fotoğrafları siler.

Revision ID: 0020_user_photos
Revises: 0019_moderator_board_access
Create Date: 2026-12-24
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0020_user_photos"
down_revision: str | None = "0019_moderator_board_access"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "user_photos",
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE", name="fk_user_photos_user_id"),
            primary_key=True,
        ),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column("content_type", sa.String(20), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("user_photos")
