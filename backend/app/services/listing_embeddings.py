"""Öneriler için embedding'leri üreten arka plan adımı (#35; FR-39, NFR-05.3, NFR-11).

jobs.run_once her turda `refresh` çağırır:
- Kategori vektörü olmayan ya da başka bir modelle üretilmiş kategoriler embed edilir.
- Embedding'i olmayan, başka bir modelle üretilmiş ya da son embed'den sonra değişmiş görünür
  ilanlardan en fazla BATCH_SIZE tanesi alınır. Metni (listing_text) değişmeyenlere yapay zekâ
  çağrısı yapılmaz, yalnızca kontrol zamanı güncellenir; değişenler tek istekte embed edilir.
- Servis yoksa veya hata verirse hiçbir şey yazılmaz, ilan etkilenmez; sonraki turda yeniden
  denenir. Loglara yalnızca kimlik ve sayı yazılır, metin yazılmaz (NFR-05).

Yapay zekâya yalnızca embeddings.listing_text gider: kategori, başlık ve açıklama. Konum,
gereksinimler ve kişi bilgisi gitmez (NFR-05.3).
"""

import hashlib
import logging
from datetime import datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.embedding import EMBEDDING_DIMENSIONS, CategoryEmbedding, ListingEmbedding
from app.models.listing import Listing, ListingStatus, ModerationStatus
from app.recommendations import Category as CategoryText
from app.recommendations import Embedder, EmbeddingUnavailable, embed_categories, listing_text

log = logging.getLogger(__name__)

BATCH_SIZE = 100
# Öneride ya da kullanıcı geçmişinde kullanılabilecek ilanlar; taslak ve iptal edilenler hariç.
_EMBEDDED_STATUSES = (ListingStatus.OPEN, ListingStatus.FULL, ListingStatus.COMPLETED)


def refresh(db: Session, embedder: Embedder | None, now: datetime) -> int:
    """Eksik ya da eskimiş embedding'leri günceller; embed edilen ilan sayısını döner."""
    if embedder is None:
        return 0
    if embedder.dimensions != EMBEDDING_DIMENSIONS:
        log.warning(
            "embeddings not stored: the embedder gives %d values, the column holds %d "
            "(EMBEDDING_DIMENSIONS)",
            embedder.dimensions,
            EMBEDDING_DIMENSIONS,
        )
        return 0
    model = getattr(embedder, "model", "unknown")
    _refresh_categories(db, embedder, model, now)
    return _refresh_listings(db, embedder, model, now)


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _refresh_categories(db: Session, embedder: Embedder, model: str, now: datetime) -> None:
    current = {
        row.category_id: row
        for row in db.scalars(select(CategoryEmbedding).where(CategoryEmbedding.model == model))
    }
    categories = db.scalars(select(Category).order_by(Category.key)).all()
    missing = [category for category in categories if category.id not in current]
    if not missing:
        return
    vectors = embed_categories(
        embedder, [CategoryText(c.key, c.name, c.description) for c in missing]
    )
    if not vectors:
        log.warning("category embeddings unavailable; retrying on the next run")
        return
    for category in missing:
        db.merge(
            CategoryEmbedding(
                category_id=category.id,
                embedding=vectors[category.key],
                model=model,
                updated_at=now,
            )
        )
    db.commit()


def _refresh_listings(db: Session, embedder: Embedder, model: str, now: datetime) -> int:
    due = db.execute(
        select(Listing, ListingEmbedding)
        .outerjoin(ListingEmbedding, ListingEmbedding.listing_id == Listing.id)
        .where(
            Listing.moderation_status == ModerationStatus.VISIBLE,
            Listing.status.in_(_EMBEDDED_STATUSES),
            or_(
                ListingEmbedding.listing_id.is_(None),
                ListingEmbedding.model != model,
                Listing.updated_at > ListingEmbedding.updated_at,
            ),
        )
        .order_by(Listing.created_at, Listing.id)
        .limit(BATCH_SIZE)
    ).all()
    if not due:
        return 0

    to_embed: list[tuple[Listing, str, str]] = []
    for listing, row in due:
        text = listing_text(listing.category.name, listing.title, listing.description)
        digest = text_hash(text)
        if row is not None and row.model == model and row.text_hash == digest:
            row.updated_at = now  # changed, but not its text: no AI call
        else:
            to_embed.append((listing, text, digest))

    if to_embed:
        try:
            vectors = embedder.embed([text for _, text, _ in to_embed])
        except EmbeddingUnavailable:
            db.rollback()
            log.warning("listing embeddings unavailable for %d listings; retrying", len(to_embed))
            return 0
        for (listing, _, digest), vector in zip(to_embed, vectors, strict=True):
            db.merge(
                ListingEmbedding(
                    listing_id=listing.id,
                    embedding=vector,
                    model=model,
                    text_hash=digest,
                    updated_at=now,
                )
            )
    db.commit()
    return len(to_embed)
