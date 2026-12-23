"""Arka plan görevi (#42): uygulama çalışırken düzenli aralıklarla zamana bağlı işleri yapar.

* Süresi dolan teklifler ve başlayan ilanlardaki bekleyen istekler (FR-25, US-18-S7)
* En az katılımcı sayısına ulaşmayan ilanların uyarısı ve iptali (#171;
  services/min_participants.py)
* Etkinlik hatırlatmaları (FR-29)
* Biten ilanların tamamlanması, yoklama ve puanlama penceresi bildirimleri (FR-33, FR-34, #49)
* Bekleyen push bildirimleri ve yeniden denemeler (FR-28, US-22-S4)
* Öneriler için ilan ve kategori embedding'leri (#35; services/listing_embeddings.py); servis
  art arda hata verirse yalnızca bu adım bazı turları atlar (listing_embeddings.Backoff)
* Anahtar kelime yedeğiyle yayınlanan içeriğin AI ile yeniden kontrolü (#112;
  services/moderation_recheck.py); aynı Backoff ile geri çekilir

Ayrı bir cron servisi gerekmez: Render'daki örnek uyuyup uyandığında birikenler işlenir.
Birden çok örnek çalışsa da güvenlidir: ilanlar satır kilidiyle, hatırlatmalar `dedup_key`
ile korunur; push bir bildirim için en kötü durumda iki kez gidebilir.
"""

import asyncio
import contextlib
import logging

from anyio import to_thread

from app.core import clock
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.moderation import TextClassifier, build_classifier
from app.recommendations import Embedder, build_embedder
from app.services import (
    listing_embeddings,
    min_participants,
    moderation_recheck,
    notification_service,
    participation_service,
    rating_service,
)
from app.services.push import PushSender, build_push_sender

log = logging.getLogger(__name__)


def run_once(
    push_sender: PushSender | None = None,
    embedder: Embedder | None = None,
    embedding_backoff: listing_embeddings.Backoff | None = None,
    classifier: TextClassifier | None = None,
    moderation_backoff: listing_embeddings.Backoff | None = None,
) -> None:
    """Tüm zamana bağlı işleri bir kez çalıştırır; her iş kendi oturumunu kullanır.
    `embedder` yoksa (API anahtarı yok) embedding adımı, `classifier` yoksa moderasyon yeniden
    kontrol adımı atlanır. Geri çekilme nesneleri turdan tura taşınır: servis art arda hata
    verince yalnızca ilgili adım bazı turları atlar."""
    sender = push_sender or build_push_sender()
    for name, job in (
        (
            "refresh listings",
            lambda db: participation_service.refresh_due_listings(db, clock.now()),
        ),
        (
            "minimum participants",
            lambda db: min_participants.process_due(db, clock.now()),
        ),
        ("reminders", lambda db: notification_service.send_reminders(db, clock.now())),
        ("ratings", lambda db: rating_service.process_due(db, clock.now())),
        ("push", lambda db: notification_service.deliver_pending_pushes(db, sender, clock.now())),
        (
            "embeddings",
            lambda db: listing_embeddings.refresh(db, embedder, clock.now(), embedding_backoff),
        ),
        (
            "moderation recheck",
            lambda db: moderation_recheck.recheck_pending(
                db, classifier, clock.now(), moderation_backoff
            ),
        ),
    ):
        try:
            with SessionLocal() as db:
                job(db)
        except Exception:
            log.exception("background job failed: %s", name)


async def _loop(interval: float) -> None:
    sender = build_push_sender()
    embedder = build_embedder()
    embedding_backoff = listing_embeddings.Backoff()
    classifier = build_classifier()
    moderation_backoff = listing_embeddings.Backoff()
    while True:
        await to_thread.run_sync(
            run_once,
            sender,
            embedder,
            embedding_backoff,
            classifier,
            moderation_backoff,
        )
        await asyncio.sleep(interval)


@contextlib.asynccontextmanager
async def background_jobs(app):  # noqa: ARG001  (FastAPI lifespan imzası)
    settings = get_settings()
    task = None
    if settings.background_jobs_enabled:
        task = asyncio.create_task(_loop(settings.background_jobs_interval_seconds))
    try:
        yield
    finally:
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
