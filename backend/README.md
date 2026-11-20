# GetIn Backend

Python 3.12 + FastAPI REST API (web ve mobil istemcilerin ortak API'si).

## Klasör yapısı

```
backend/app/
├── main.py            # create_app(): CORS + router'lar; giriş noktası `app.main:app`
├── core/
│   ├── config.py      # Ayarlar (.env / ortam değişkenleri)
│   └── database.py    # SQLAlchemy engine, SessionLocal, get_db()
├── api/routers/       # Uç noktalar (her alan için bir router: health, auth, listings, ...)
├── schemas/           # Pydantic istek/yanıt modelleri
├── models/            # SQLAlchemy ORM modelleri (Base: models/base.py)
├── services/          # İş kuralları
└── repositories/      # Veritabanı sorguları
```

Testler repo kökündeki `tests/backend/` altındadır.

## Çalıştırma

Docker ile (repo kökünden):

```bash
cp .env.example .env
docker compose up backend      # db de otomatik başlar
```

Docker olmadan (PostgreSQL'in localhost:5432'de çalıştığı varsayılır):

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

- API: http://localhost:8000
- Swagger dokümantasyonu: http://localhost:8000/docs
- `GET /health` → uygulama ayakta mı
- `GET /health/db` → veritabanına erişilebiliyor mu (erişilemezse 503)

## Ayarlar

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg://getin:getin@localhost:5432/getin` | `postgres://` / `postgresql://` otomatik olarak psycopg sürücüsüne çevrilir (Neon, Render ve docker-compose adresleri olduğu gibi kullanılabilir) |
| `JWT_SECRET` | `change-me` | Kimlik doğrulama (issue #24) |
| `CORS_ORIGINS` | `http://localhost:5173,http://localhost:8081,http://localhost:19006` | Virgülle ayrılmış izinli kaynaklar (web + Expo) |
| `ENVIRONMENT` | `development` | |
| `GEMINI_API_KEY` | (boş) | İçerik moderasyonu ve öneriler; boşsa moderasyon yalnızca anahtar kelime listesini, öneriler kategori yedeğini kullanır |
| `GEMINI_MODERATION_MODEL` | `gemini-3.5-flash-lite` | Moderasyonda kullanılan Gemini modeli |
| `MODERATION_TIMEOUT_SECONDS` | `10` | Gemini isteğinin zaman aşımı (saniye); en az 10 |
| `GEMINI_EMBEDDING_MODEL` | `gemini-embedding-001` | Önerilerde kullanılan Gemini embedding modeli |
| `EMBEDDING_DIMENSIONS` | `768` | Embedding vektörünün boyutu |
| `EMBEDDING_TIMEOUT_SECONDS` | `10` | Embedding isteğinin zaman aşımı (saniye); en az 10 |

## Test ve lint

Repo kökünden:

```bash
pip install -r backend/requirements-dev.txt
python -m pytest tests/backend
cd backend && ruff check . ../tests/backend && ruff format --check . ../tests/backend
```

API testleri gerçek PostgreSQL yerine bellek içi SQLite kullanır, bu yüzden veritabanı kurmadan çalışır.
