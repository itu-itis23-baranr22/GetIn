"""Bildirimde kişinin adı yerine kimliği: notifications.actor_id (FR-06.1, #42)

Eski bildirimlerin metninde ad yazılıydı. Metin ad olmadan yeniden kurulur; kişi katılım
isteğinden bulunur. `new_message` bildiriminde yazar saklanmadığı için metin adsız kalır.

Revision ID: 0009_notification_actor
Revises: 0008_moderation
Create Date: 2026-11-28
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0009_notification_actor"
down_revision: str | None = "0008_moderation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

notifications = sa.table(
    "notifications",
    sa.column("id", sa.Uuid()),
    sa.column("type", sa.String()),
    sa.column("title", sa.String()),
    sa.column("body", sa.String()),
    sa.column("listing_id", sa.Uuid()),
    sa.column("join_request_id", sa.Uuid()),
    sa.column("actor_id", sa.Uuid()),
)
listings = sa.table("listings", sa.column("id", sa.Uuid()), sa.column("title", sa.String()))
join_requests = sa.table(
    "join_requests", sa.column("id", sa.Uuid()), sa.column("applicant_id", sa.Uuid())
)
users = sa.table("users", sa.column("id", sa.Uuid()), sa.column("display_name", sa.String()))


def _body(type_: str, title: str, listing_title: str | None, has_actor: bool) -> str:
    if listing_title is None:
        return f"{title}."
    if type_ == "new_message":
        end = "panosuna yeni bir mesaj yazıldı."
    elif type_ == "participant_left":
        end = "etkinliğinden ayrıldı." if has_actor else "etkinliğinden bir katılımcı ayrıldı."
    elif title == "Yeni katılımcı":
        end = "etkinliğine katıldı." if has_actor else "etkinliğine bir kişi katıldı."
    else:
        end = "etkinliğine katılmak istiyor." if has_actor else "etkinliğine yeni bir istek geldi."
    return f'"{listing_title}" {end}'


def upgrade() -> None:
    with op.batch_alter_table("notifications") as batch:
        batch.add_column(sa.Column("actor_id", sa.Uuid(), nullable=True))
        batch.create_foreign_key(
            "fk_notifications_actor_id", "users", ["actor_id"], ["id"], ondelete="SET NULL"
        )
    op.create_index("ix_notifications_actor_id", "notifications", ["actor_id"])

    connection = op.get_bind()
    rows = connection.execute(
        sa.select(
            notifications.c.id,
            notifications.c.type,
            notifications.c.title,
            listings.c.title.label("listing_title"),
            join_requests.c.applicant_id,
        )
        .select_from(
            notifications.outerjoin(
                listings, listings.c.id == notifications.c.listing_id
            ).outerjoin(join_requests, join_requests.c.id == notifications.c.join_request_id)
        )
        .where(
            notifications.c.type.in_(["join_request_received", "participant_left", "new_message"])
        )
    ).all()
    for row in rows:
        # İlan bağlantısı kopmuşsa metin yalnızca başlıktır; ad eklenmez.
        named = row.listing_title is not None and row.type != "new_message"
        actor_id = row.applicant_id if named else None
        connection.execute(
            notifications.update()
            .where(notifications.c.id == row.id)
            .values(
                actor_id=actor_id,
                body=_body(row.type, row.title, row.listing_title, actor_id is not None),
            )
        )


def downgrade() -> None:
    connection = op.get_bind()
    rows = connection.execute(
        sa.select(notifications.c.id, notifications.c.body, users.c.display_name).select_from(
            notifications.join(users, users.c.id == notifications.c.actor_id)
        )
    ).all()
    for row in rows:
        connection.execute(
            notifications.update()
            .where(notifications.c.id == row.id)
            .values(body=f"{row.display_name} {row.body}")
        )
    op.drop_index("ix_notifications_actor_id", table_name="notifications")
    with op.batch_alter_table("notifications") as batch:
        batch.drop_constraint("fk_notifications_actor_id", type_="foreignkey")
        batch.drop_column("actor_id")
