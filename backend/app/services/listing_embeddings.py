"""Öneriler için embedding'leri üreten arka plan adımı (#35; FR-39, NFR-05.3, NFR-11).

jobs.run_once her turda `refresh` çağırır:
- Kategori vektörü olmayan ya da başka bir modelle üretilmiş kategoriler embed edilir.
- Embedding'i olmayan, başka bir modelle üretilmiş ya da son embed'den sonra değişmiş görünür
  ilanlardan en fazla BATCH_SIZE tanesi alınır. Metni (listing_text) değişmeyenlere yapay zekâ
  çağrısı yapılmaz, yalnızca embedding satırının zamanı güncellenir; değişenler tek istekte
  embed edilir.
- Embedding satırının `updated_at`'i, okunan ilanın `updated_at`'idir, turun zamanı değil.
  Düzenleme zamanını yapay zekâ moderasyonundan önce alır ve sonra commit eder; arada çalışan
  bir tur eski metni embed eder. Turun zamanı yazılsaydı embedding düzenlemeden yeni görünür ve
  yeni metin hiç embed edilmezdi (#90 review).
- Öneri sorguları yalnızca ayarlardaki modelin vektörlerini kullanır (services/recommendations.py);
  başka modelin vektörü bu adım onu yeniden üretene kadar yokmuş gibi sayılır.
- Servis yoksa veya hata verirse hiçbir şey yazılmaz, ilan etkilenmez; sonraki turlarda yeniden
  denenir. Art arda hatalarda adım geri çekilir (Backoff), kota aşımında (HTTP 429) daha uzun.
  Loglara yalnızca kimlik ve sayı yazılır, metin yazılmaz (NFR-05).

Yapay zekâya yalnızca embeddings.listing_text gider: kategori, başlık ve açıklama. Konum,
gereksinimler ve kişi bilgisi gitmez (NFR-05.3).
"""

import hashlib
import logging
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.embedding import EMBEDDING_DIMENSIONS, CategoryEmbedding, ListingEmbedding
from app.models.listing import Listing, ListingStatus, ModerationStatus
from app.recommendations import Category as CategoryText
from app.recommendations import Embedder, EmbeddingUnavailable, category_text, listing_text

log = logging.getLogger(__name__)

BATCH_SIZE = 100
# Öneride ya da kullanıcı geçmişinde kullanılabilecek ilanlar; taslak ve iptal edilenler hariç.
_EMBEDDED_STATUSES = (ListingStatus.OPEN, ListingStatus.FULL, ListingStatus.COMPLETED)

# Geri çekilme: n. ardışık hatadan sonra 2^(n-1) tur atlanır, en çok MAX_SKIPPED_RUNS; kota
# aşımında (HTTP 429) QUOTA_FACTOR katı, en çok MAX_SKIPPED_RUNS_AFTER_QUOTA. Varsayılan 30 sn
# aralıkla: 30 sn, 1, 2, 4, en çok 8 dakika; 429'da 5, 10, 20, 40, en çok 60 dakika.
MAX_SKIPPED_RUNS = 16
QUOTA_FACTOR = 10
MAX_SKIPPED_RUNS_AFTER_QUOTA = 120


@dataclass
class Backoff:
    """Embedding servisi art arda hata verdikçe adım daha seyrek denenir (#90 review).

    Durum bellektedir: jobs._loop turdan tura taşır, uygulama yeniden başlayınca sıfırlanır.
    Hatasız biten bir tur sayacı sıfırlar. Yalnızca embedding adımını etkiler; hatırlatma, bildirim
    ve push gibi diğer işler her turda çalışır.
    """

    failures: int = 0  # art arda hata sayısı
    runs_to_skip: int = 0

    def should_run(self) -> bool:
        """Bu tur denenecek mi; atlanacak tur sayısı burada azalır."""
        if self.runs_to_skip > 0:
            self.runs_to_skip -= 1
            return False
        return True

    def succeeded(self) -> None:
        self.failures = 0
        self.runs_to_skip = 0

    def failed(self, *, quota_exceeded: bool) -> None:
        self.failures += 1
        runs = min(2 ** min(self.failures - 1, 10), MAX_SKIPPED_RUNS)
        if quota_exceeded:
            runs = min(runs * QUOTA_FACTOR, MAX_SKIPPED_RUNS_AFTER_QUOTA)
        self.runs_to_skip = runs


def refresh(
    db: Session, embedder: Embedder | None, now: datetime, backoff: Backoff | None = None
) -> int:
    """Eksik ya da eskimiş embedding'leri günceller; embed edilen ilan sayısını döner.
    `backoff` (arka plan görevi) verilirse servis hatalarından sonra bazı turlar atlanır."""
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
    if backoff is not None and not backoff.should_run():
        return 0
    model = getattr(embedder, "model", "unknown")
    try:
        _refresh_categories(db, embedder, model, now)
        embedded = _refresh_listings(db, embedder, model)
    except EmbeddingUnavailable as exc:
        db.rollback()
        if backoff is None:
            log.warning("embeddings unavailable; retrying on the next run")
        else:
            backoff.failed(quota_exceeded=exc.status == 429)
            log.warning(
                "embeddings unavailable (%d failures in a row%s); skipping the next %d runs",
                backoff.failures,
                ", quota exceeded" if exc.status == 429 else "",
                backoff.runs_to_skip,
            )
        return 0
    if backoff is not None:
        backoff.succeeded()
    return embedded


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _refresh_categories(db: Session, embedder: Embedder, model: str, now: datetime) -> None:
    """Raises EmbeddingUnavailable when the service fails; nothing is written then."""
    current = {
        row.category_id: row
        for row in db.scalars(select(CategoryEmbedding).where(CategoryEmbedding.model == model))
    }
    categories = db.scalars(select(Category).order_by(Category.key)).all()
    missing = [category for category in categories if category.id not in current]
    if not missing:
        return
    vectors = embedder.embed(
        [category_text(CategoryText(c.key, c.name, c.description)) for c in missing]
    )
    for category, vector in zip(missing, vectors, strict=True):
        db.merge(
            CategoryEmbedding(
                category_id=category.id, embedding=vector, model=model, updated_at=now
            )
        )
    db.commit()


def _refresh_listings(db: Session, embedder: Embedder, model: str) -> int:
    """Raises EmbeddingUnavailable when the service fails; refresh rolls back then."""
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

    # `updated_at` of an embedding is the `updated_at` of the listing that was read, not the time
    # of this run: an edit that started before this run commits an earlier time (see above).
    to_embed: list[tuple[Listing, str, str]] = []
    for listing, row in due:
        text = listing_text(listing.category.name, listing.title, listing.description)
        digest = text_hash(text)
        if row is not None and row.model == model and row.text_hash == digest:
            row.updated_at = listing.updated_at  # changed, but not its text: no AI call
        else:
            to_embed.append((listing, text, digest))

    if to_embed:
        vectors = embedder.embed([text for _, text, _ in to_embed])
        for (listing, _, digest), vector in zip(to_embed, vectors, strict=True):
            db.merge(
                ListingEmbedding(
                    listing_id=listing.id,
                    embedding=vector,
                    model=model,
                    text_hash=digest,
                    updated_at=listing.updated_at,
                )
            )
    db.commit()
    return len(to_embed)
