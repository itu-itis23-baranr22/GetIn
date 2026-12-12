"""Kullanıcı sorguları."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


def get_by_id(db: Session, user_id: uuid.UUID) -> User | None:
    return db.get(User, user_id)


def get_by_email(db: Session, normalized_email: str) -> User | None:
    """`normalized_email` strip + lower uygulanmış olmalıdır (bkz. schemas.auth)."""
    return db.scalar(select(User).where(User.email == normalized_email))
