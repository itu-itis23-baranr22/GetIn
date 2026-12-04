"""The Expo delivery migration upgrades existing notifications and can be downgraded."""

import uuid

import sqlalchemy as sa
from alembic import command

from .test_0009_profiles import add_user, database, foreign_key_problems, tables  # noqa: F401


def test_push_delivery_migration_preserves_notifications(database):  # noqa: F811
    config, engine = database
    command.upgrade(config, "0013_club_memberships")
    notification_id = uuid.uuid4().hex
    with engine.begin() as connection:
        user_id = add_user(connection)
        connection.execute(
            sa.text(
                "INSERT INTO notifications (id, user_id, type, title, body, push_status, "
                "push_attempts, push_next_attempt_at) VALUES "
                "(:notification, :user, 'join_request_approved', 'Title', 'Body', 'pending', 0, "
                "CURRENT_TIMESTAMP)"
            ),
            {"notification": notification_id, "user": user_id},
        )

    command.upgrade(config, "head")
    assert "push_deliveries" in tables(engine)
    with engine.begin() as connection:
        assert connection.scalar(sa.text("SELECT count(*) FROM notifications")) == 1
        connection.execute(
            sa.text(
                "INSERT INTO push_deliveries (notification_id, token_key, token_updated_at, "
                "status, attempts, next_attempt_at) VALUES "
                "(:notification, :token, CURRENT_TIMESTAMP, 'pending', 0, CURRENT_TIMESTAMP)"
            ),
            {"notification": notification_id, "token": "a" * 64},
        )
    assert not foreign_key_problems(engine)

    command.downgrade(config, "0013_club_memberships")
    assert "push_deliveries" not in tables(engine)
    with engine.begin() as connection:
        assert connection.scalar(sa.text("SELECT count(*) FROM notifications")) == 1
