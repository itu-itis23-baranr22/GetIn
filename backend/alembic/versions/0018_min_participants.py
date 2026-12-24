"""En az katılımcı sayısı ve otomatik iptal (#171)

* `listings.min_participants`: isteğe bağlı; organizatör dahil en az bu kadar kişi (2 –
  kapasite). Boşsa kural yoktur; mevcut ilanlar boş kalır.
* `listings.cancelled_by_system`: başlangıca 3 saat kala sayıya ulaşılmadığı için sistemin iptal
  ettiği ilan. Organizatöre ceza yazılmaz (FR-37.2). Mevcut iptallerde false.
* Yeni bildirim türü `participants_needed` (başlangıca 24 saat kala organizatöre uyarı).

CHECK kısıtları 0014'teki gibi yalnızca PostgreSQL'de eklenir ve değişir: SQLite'ta (yalnızca
testler) kısıt değiştirmek tabloyu yeniden kurmayı gerektirir ve bağlı satırları (CASCADE)
silerdi. Testlerde tablolar modellerden kurulduğu için kısıtlar orada günceldir.

Revision ID: 0018_min_participants
Revises: 0017_more_categories
Create Date: 2026-12-23
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0018_min_participants"
down_revision: str | None = "0017_more_categories"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# 0006_notifications.NOTIFICATION_TYPES; migration'lar uygulama koduna bağlı kalmasın diye kopya.
OLD_TYPES = (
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
)
NEW_TYPES = (*OLD_TYPES, "participants_needed")
MIN_PARTICIPANTS_CHECK = (
    "min_participants IS NULL OR (min_participants >= 2 AND min_participants <= capacity)"
)


def _is_sqlite() -> bool:
    return op.get_bind().dialect.name == "sqlite"


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def _notification_types(types: tuple[str, ...]) -> None:
    op.drop_constraint("ck_notifications_type", "notifications", type_="check")
    op.create_check_constraint("ck_notifications_type", "notifications", _in("type", types))


def _drop_column(table: str, column: str) -> None:
    if _is_sqlite():
        # SQLite 3.35+ sütunu yerinde siler; batch modu tabloyu yeniden kurar ve bağlı satırları
        # (CASCADE) silerdi.
        op.execute(f"ALTER TABLE {table} DROP COLUMN {column}")
    else:
        op.drop_column(table, column)


def upgrade() -> None:
    op.add_column("listings", sa.Column("min_participants", sa.Integer(), nullable=True))
    op.add_column(
        "listings",
        sa.Column("cancelled_by_system", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    if not _is_sqlite():
        op.create_check_constraint(
            "ck_listings_min_participants", "listings", MIN_PARTICIPANTS_CHECK
        )
        _notification_types(NEW_TYPES)


def downgrade() -> None:
    # Yeni türdeki bildirimler eski kısıta uymaz; uyarılar yalnızca bilgi verir, silinir.
    op.execute("DELETE FROM notifications WHERE type = 'participants_needed'")
    op.execute("DELETE FROM disabled_push_types WHERE type = 'participants_needed'")
    if not _is_sqlite():
        _notification_types(OLD_TYPES)
        op.drop_constraint("ck_listings_min_participants", "listings", type_="check")
    _drop_column("listings", "cancelled_by_system")
    _drop_column("listings", "min_participants")
