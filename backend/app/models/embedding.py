"""Öneriler için saklanan embedding'ler (#35; FR-39, DesignSpec 6.1).

Embedding'ler ilan kaydedildikten sonra arka plan görevinde hesaplanır (services/jobs.py,
services/listing_embeddings.py), istek başına değil. PostgreSQL'de pgvector `vector(768)`
sütunlarıdır; sıralama `<=>` (kosinüs uzaklığı) ile tek sorguda yapılır.
"""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.types import EmbeddingVector, UtcDateTime

# Sütunun boyutu; EMBEDDING_DIMENSIONS ayarı (varsayılan 768) bununla aynı olmalıdır. Farklı
# boyuttaki vektörler saklanmaz (bkz. listing_embeddings.refresh).
EMBEDDING_DIMENSIONS = 768


class ListingEmbedding(Base):
    __tablename__ = "listing_embeddings"

    listing_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("listings.id", ondelete="CASCADE", name="fk_listing_embeddings_listing_id"),
        primary_key=True,
    )
    embedding: Mapped[list[float]] = mapped_column(EmbeddingVector(EMBEDDING_DIMENSIONS))
    # Embedding'i üreten model; model değişince vektörler yeniden hesaplanır.
    model: Mapped[str] = mapped_column(String(100))
    # embeddings.listing_text'in SHA-256'sı: metin değişmediyse yapay zekâya yeniden gidilmez.
    text_hash: Mapped[str] = mapped_column(String(64))
    # Embed edilen ilan sürümünün `updated_at`'i, embed zamanı değil: ilanın `updated_at`'i bundan
    # büyükse ilan yeniden denetlenir (bkz. services/listing_embeddings.py).
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime)


class CategoryEmbedding(Base):
    __tablename__ = "category_embeddings"

    category_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("categories.id", ondelete="CASCADE", name="fk_category_embeddings_category_id"),
        primary_key=True,
    )
    embedding: Mapped[list[float]] = mapped_column(EmbeddingVector(EMBEDDING_DIMENSIONS))
    model: Mapped[str] = mapped_column(String(100))
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime)
