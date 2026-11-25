# GetIn Backend

Python 3.12 + FastAPI REST API (web ve mobil istemcilerin ortak API'si).

## Klasör yapısı

```
backend/alembic/versions/  # Veritabanı migration'ları
backend/app/
├── main.py            # create_app(): CORS, hata formatı, router'lar; giriş noktası `app.main:app`
├── core/
│   ├── config.py      # Ayarlar (.env / ortam değişkenleri)
│   ├── database.py    # SQLAlchemy engine, SessionLocal, get_db()
│   ├── errors.py      # application/problem+json hata formatı, ApiError
│   ├── security.py    # bcrypt şifre hash'i, JWT
│   └── clock.py       # Zaman kaynağı (testlerde değiştirilir)
├── api/deps.py        # get_current_user, require_role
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
alembic upgrade head
uvicorn app.main:app --reload
```

Docker ile çalışırken `alembic upgrade head` backend açılırken otomatik çalışır.

## Veritabanı migration'ları (Alembic)

`backend/` içinden:

```bash
alembic upgrade head                       # şemayı son sürüme getirir
alembic upgrade head --sql                 # veritabanına bağlanmadan SQL'i gösterir
alembic revision -m "add listings table"   # yeni migration dosyası
alembic downgrade -1                       # son migration'ı geri alır
```

Yeni bir model eklediğinizde `app/models/__init__.py`'ye de import edin, yoksa Alembic onu görmez.

## Kimlik doğrulama ve hatalar

- `/api/v1/auth/register`, `/api/v1/auth/login` → 24 saat geçerli JWT; `Authorization: Bearer <token>`.
- `/api/v1/auth/logout` token'ı sunucuda geçersiz kılar.
- `DELETE /api/v1/users/me` (gövde: `{"password": "…"}`) hesabı siler (FR-06). Satır kalır,
  kişisel veriler silinir ve `deleted_at` dolar; başlamamış ilanlar iptal edilir. Silinmiş
  kullanıcının token'ları geçersizdir. Ayrıntılar ve sonra eklenecek adımlar:
  `app/services/account_service.py`.
- Korunan bir uç nokta için `Depends(get_current_user)`, role özel uç nokta için
  `dependencies=[Depends(require_role(UserRole.MODERATOR))]` kullanın.
- Hatalar `application/problem+json` olarak döner. İş kuralı hatası için
  `raise ApiError(409, "LISTING_FULL", "Listing full", "…")` yeterlidir. Belirli bir alana ait
  iş kuralı hatası (422) için `raise field_error("startTime", "start_time_in_past", "…")`.
- Girişin isteğe bağlı olduğu uç noktalarda `Depends(get_optional_user)` (token yoksa `None`).

## İlanlar (#28)

- `POST /api/v1/listings` ilan yayımlar (günde en fazla 5), `GET /api/v1/listings/{id}` gösterir,
  `PATCH /api/v1/listings/{id}` düzenler, `POST /api/v1/listings/{id}/cancel` iptal eder.
- `GET /api/v1/categories`: sabit kategori listesi. Kategori id'leri anahtardan türetilir
  (`category_id_for("hiking")`), bu yüzden her ortamda aynıdır.
- Tam buluşma noktası yalnızca organizatöre döner; diğerleri ilçeyi (`publicArea`) görür. İlçe,
  `app/services/geo.py`'de İstanbul ilçe merkezlerinden en yakını seçilerek bulunur.
- Metin her oluşturma ve metin düzenlemesinde moderasyondan geçer; işaretlenen ilan
  `under_review` olur ve yalnızca organizatör görür.

- API: http://localhost:8000
- Swagger dokümantasyonu: http://localhost:8000/docs
- `GET /health` → uygulama ayakta mı
- `GET /health/db` → veritabanına erişilebiliyor mu (erişilemezse 503)

## Ayarlar

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg://getin:getin@localhost:5432/getin` | `postgres://` / `postgresql://` otomatik olarak psycopg sürücüsüne çevrilir (Neon, Render ve docker-compose adresleri olduğu gibi kullanılabilir) |
| `JWT_SECRET` | `change-me` | JWT imza anahtarı. `ENVIRONMENT=production` iken varsayılan değerle uygulama açılmaz |
| `ACCESS_TOKEN_TTL_HOURS` | `24` | Oturum süresi (NFR-03) |
| `BCRYPT_ROUNDS` | `12` | bcrypt maliyeti (testlerde 4) |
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
