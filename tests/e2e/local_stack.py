"""Uçtan uca testler için yerel backend (WBS-3.3, #54).

Canlı API yalnızca Vercel adresine CORS izni verir ve canlıya henüz deploy edilmemiş özellikler
(develop) orada denenemez. Bu betik backend'i geçici bir SQLite veritabanıyla başlatır: tablolar
kurulur; kategoriler, İTÜ ve moderasyon anahtar kelimeleri eklenir; isterse test hesapları açılır.
Gerçek e-posta ve AI servisine istek gitmez.

    python tests/e2e/local_stack.py --accounts 3           # http://127.0.0.1:8000
    # başka terminalde: senaryolar ve web testleri bu adrese karşı (README'ye bakın)

Açılan test hesaplarının bilgileri ekrana `SMOKE_...` satırları olarak yazılır.
"""

from __future__ import annotations

import argparse
import math
import os
import sqlite3
import sys
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

PASSWORD = "e2e-local-password"


def configure(database: Path, web_origin: str, background_jobs: bool = False) -> None:
    # Ortam değişkenleri .env'den önce gelir: yereldeki gerçek anahtarlar kullanılmaz.
    os.environ.update(
        DATABASE_URL=f"sqlite:///{database.as_posix()}",
        ENVIRONMENT="development",
        # Arka plan görevi biten ilanları tamamlar (yoklama testi, R-01). AI, e-posta ve push
        # anahtarları boş olduğundan dışarıya istek göndermez.
        BACKGROUND_JOBS_ENABLED="true" if background_jobs else "false",
        BACKGROUND_JOBS_INTERVAL_SECONDS="10",
        GEMINI_API_KEY="",
        BREVO_API_KEY="",
        BCRYPT_ROUNDS="4",
        JWT_SECRET="local-e2e-secret-of-at-least-32-bytes",
        CORS_ORIGINS=web_origin,
    )


def enable_sqlite_features() -> None:
    from sqlalchemy import event
    from sqlalchemy.engine import Engine

    @event.listens_for(Engine, "connect")
    def on_connect(connection, _record):
        if not isinstance(connection, sqlite3.Connection):
            return
        connection.execute("PRAGMA foreign_keys=ON")
        # Mesafe filtresi (US-16-S3); bazı SQLite derlemelerinde bu fonksiyonlar yoktur.
        try:
            connection.execute("SELECT radians(1), sin(1), cos(1)")
        except sqlite3.OperationalError:
            for name in ("radians", "sin", "cos"):
                connection.create_function(name, 1, getattr(math, name), deterministic=True)


def seed() -> None:
    import app.models  # noqa: F401  (tabloların metadata'ya kaydolması için)
    from app.core.database import SessionLocal, engine
    from app.models.base import Base
    from app.models.category import Category, category_id_for
    from app.models.moderation import ModerationKeyword
    from app.models.university import University, UniversityDomain
    from app.moderation import DEFAULT_KEYWORDS
    from app.moderation.text import normalize
    from app.recommendations.default_categories import DEFAULT_CATEGORIES

    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        for category in DEFAULT_CATEGORIES:
            db.add(
                Category(
                    id=category_id_for(category.category_id),
                    key=category.category_id,
                    name=category.name,
                    description=category.description,
                )
            )
        itu = University(id=uuid.uuid4(), name="İstanbul Teknik Üniversitesi")
        db.add(itu)
        db.flush()
        db.add(UniversityDomain(id=uuid.uuid4(), domain="itu.edu.tr", university_id=itu.id))
        seen = set()
        for keyword in DEFAULT_KEYWORDS:
            key = normalize(keyword.text)
            if key not in seen:
                seen.add(key)
                db.add(
                    ModerationKeyword(
                        id=uuid.uuid4(),
                        keyword=keyword.text,
                        normalized=key,
                        category=keyword.category.value,
                        created_at=datetime.now(UTC),
                    )
                )
        db.commit()


def create_accounts(count: int) -> list[str]:
    from fastapi.testclient import TestClient

    from app.main import create_app

    lines = []
    with TestClient(create_app()) as client:
        for index in range(1, count + 1):
            email = f"e2e{index}@example.com"
            response = client.post(
                "/api/v1/auth/register",
                json={
                    "name": f"E2E User {index}",
                    "email": email,
                    "password": PASSWORD,
                    "isAdult": True,
                    "privacyNoticeAccepted": True,
                },
            )
            response.raise_for_status()
            suffix = "" if index == 1 else f"_{index}"
            lines += [f"SMOKE_EMAIL{suffix}={email}", f"SMOKE_PASSWORD{suffix}={PASSWORD}"]
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Uçtan uca testler için yerel backend (#54)")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--web-origin", default="http://localhost:4173")
    parser.add_argument("--accounts", type=int, default=0, choices=range(0, 4))
    parser.add_argument(
        "--background-jobs",
        action="store_true",
        help="arka plan görevini aç (biten ilanların tamamlanması; R-01 yoklama testi için)",
    )
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    database = Path(tempfile.gettempdir()) / f"getin-e2e-{uuid.uuid4().hex[:8]}.db"
    configure(database, args.web_origin, args.background_jobs)
    enable_sqlite_features()
    seed()
    accounts = create_accounts(args.accounts)
    print(f"Veritabanı: {database}", flush=True)
    for line in accounts:
        print(line, flush=True)

    import uvicorn

    uvicorn.run("app.main:create_app", factory=True, host="127.0.0.1", port=args.port)
    return 0


if __name__ == "__main__":
    sys.exit(main())
