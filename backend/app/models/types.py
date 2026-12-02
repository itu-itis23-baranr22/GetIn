"""Ortak sütun tipleri."""

import json
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

# İçe aktarınca PostgreSQL yansıtması `vector` tipini tanır (alembic check, autogenerate).
from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, Text
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator, TypeEngine


class UtcDateTime(TypeDecorator[datetime]):
    """Zamanı her zaman UTC ve timezone bilgisiyle saklar ve okur.

    PostgreSQL'de TIMESTAMPTZ'dir. SQLite (testler) timezone saklamadığı için okunan
    değere UTC eklenir; böylece karşılaştırmalar iki veritabanında da aynı çalışır.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Naive datetimes are not allowed; use app.core.clock.now()")
        return value.astimezone(UTC)

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value


class EmbeddingVector(TypeDecorator[list[float]]):
    """Embedding vektörü (#35). PostgreSQL'de pgvector `vector(n)`: benzerlik sorguda `<=>` ile
    hesaplanır. Diğer veritabanlarında (SQLite testleri) aynı değer JSON metni olarak saklanır.
    Her iki durumda da Python tarafında `list[float]`'tır."""

    impl = Text
    cache_ok = True

    def __init__(self, dimensions: int) -> None:
        super().__init__()
        self.dimensions = dimensions

    def load_dialect_impl(self, dialect: Dialect) -> TypeEngine[Any]:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(Vector(self.dimensions))
        return dialect.type_descriptor(Text())

    def process_bind_param(self, value: Sequence[float] | None, dialect: Dialect) -> Any:
        if value is None:
            return None
        values = [float(x) for x in value]
        return values if dialect.name == "postgresql" else json.dumps(values)

    def process_result_value(self, value: Any, dialect: Dialect) -> list[float] | None:
        if value is None:
            return None
        # pgvector numpy dizisi döner; SQLite'ta JSON metni.
        return [float(x) for x in (json.loads(value) if isinstance(value, str) else value)]
