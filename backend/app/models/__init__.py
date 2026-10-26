"""SQLAlchemy ORM models.

Every model inherits from ``Base`` and is imported here, so that
``Base.metadata`` knows about all tables.
"""

from app.models.base import Base

__all__ = ["Base"]
