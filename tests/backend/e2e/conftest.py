"""Uçtan uca senaryoların testleri (#54): ilan testlerinin uygulama ve kategori fixture'ları.

Mesafe filtresi (US-16-S3) trigonometri fonksiyonları kullanır; bazı SQLite derlemelerinde
bunlar olmadığı için bellek içi veritabanına Python'dan eklenir.
"""

import math
import sqlite3

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.models.base import Base

from ..listings.conftest import (  # noqa: F401
    client,
    itu,
    keyword_moderation,
    seed_categories,
)


@pytest.fixture
def session_factory():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )

    @event.listens_for(engine, "connect")
    def add_math_functions(connection, _record):
        try:
            connection.execute("SELECT radians(1), sin(1), cos(1)")
        except sqlite3.OperationalError:
            for name in ("radians", "sin", "cos"):
                connection.create_function(name, 1, getattr(math, name), deterministic=True)

    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, expire_on_commit=False)
    engine.dispose()
