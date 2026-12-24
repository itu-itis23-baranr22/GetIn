"""Moderatörün vaka panosunu görüntülemesi işlem kaydına yazılır (#170, NFR-20)

`moderator_actions.action` CHECK kısıtına `view_board` eklenir. Başka tablo değişmez.

SQLite'ta kısıt ancak tablo yeniden kurularak değişir (batch). `moderator_actions`'a başka
tablodan yabancı anahtar yoktur, bu yüzden yeniden kurmak satır silmez (0014'teki
`moderation_cases` durumunun aksine).

`downgrade`, `view_board` kaydı varsa hiçbir şeyi değiştirmeden durur: işlem kaydı (NFR-20)
sessizce silinmemeli.

NOT (#170): 0018_min_participants'ın (#175) arkasındadır; bu PR #161 (0017) ve #175'ten (0018)
sonra merge edilmeli.

Revision ID: 0019_moderator_board_access
Revises: 0018_min_participants
Create Date: 2026-12-24
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0019_moderator_board_access"
down_revision: str | None = "0018_min_participants"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_ACTIONS = (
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
NEW_ACTIONS = (*OLD_ACTIONS, "view_board")
CHECK = "ck_moderator_actions_action"


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def _replace_check(actions: tuple[str, ...]) -> None:
    with op.batch_alter_table("moderator_actions") as batch:
        batch.drop_constraint(CHECK, type_="check")
        batch.create_check_constraint(CHECK, _in("action", actions))


def upgrade() -> None:
    _replace_check(NEW_ACTIONS)


def downgrade() -> None:
    actions = sa.table("moderator_actions", sa.column("action", sa.String()))
    used = (
        op.get_bind()
        .execute(
            sa.select(sa.func.count()).select_from(actions).where(actions.c.action == "view_board")
        )
        .scalar_one()
    )
    if used:
        raise RuntimeError(
            f"Cannot downgrade 0019: the audit log has {used} 'view_board' record(s) and the "
            "old check constraint does not allow them. Nothing was changed."
        )
    _replace_check(OLD_ACTIONS)
