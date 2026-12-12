"""Tek zaman kaynağı. Testler `app.core.clock.now`'u değiştirerek zamanı ileri alır.

Kullanım: `from app.core import clock` ve `clock.now()` (doğrudan `now`'u import etmeyin,
yoksa testteki değişiklik görünmez).
"""

from datetime import UTC, datetime


def now() -> datetime:
    """Şu anki zaman, UTC ve timezone bilgisiyle."""
    return datetime.now(UTC)
