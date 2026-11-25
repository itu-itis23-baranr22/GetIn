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

| Migration | İçerik |
|---|---|
| `0001_auth_tables` | `users`, `revoked_tokens`, `login_attempts` (#24) |
| `0002_profiles` | `categories` (10 kategoriyle dolu), `user_interests`; `users`'a `photo_url`, `bio`, `bio_status` (#25) |

Kategori kimlikleri slug'dan `uuid5` ile türetilir (`app.models.category.category_id`), bu yüzden
her veritabanında aynıdır. Kategori listesini değiştirmek için yeni bir migration yazın;
`0002_profiles` listenin kendi kopyasını tutar ve `app/recommendations/default_categories.py` ile
eşitliğini `tests/backend/migrations` denetler.

## Kimlik doğrulama ve hatalar

- `/api/v1/auth/register`, `/api/v1/auth/login` → 24 saat geçerli JWT; `Authorization: Bearer <token>`.
- `/api/v1/auth/logout` token'ı sunucuda geçersiz kılar.
- Korunan bir uç nokta için `Depends(get_current_user)`, role özel uç nokta için
  `dependencies=[Depends(require_role(UserRole.MODERATOR))]` kullanın.
- Hatalar `application/problem+json` olarak döner. İş kuralı hatası için
  `raise ApiError(409, "LISTING_FULL", "Listing full", "…")` yeterlidir. Veritabanına bakmayı
  gerektiren bir alan hatası için `raise validation_failed("interests.1.categoryId", "…")`
  FastAPI'nin 422 yanıtıyla aynı gövdeyi döner.

- API: http://localhost:8000
- Swagger dokümantasyonu: http://localhost:8000/docs
- `GET /health` → uygulama ayakta mı
- `GET /health/db` → veritabanına erişilebiliyor mu (erişilemezse 503)

## Profil ve kategoriler

| Uç nokta | Giriş | Açıklama |
|---|---|---|
| `GET /api/v1/categories` | gerekmez | Önceden tanımlı kategoriler, ada göre sıralı (FR-04) |
| `GET /api/v1/users/me` | gerekir | Kendi profilim: e-posta, bio ve `bioStatus` dahil |
| `PATCH /api/v1/users/me` | gerekir | Yalnızca gönderilen alanlar değişir (US-04) |
| `GET /api/v1/users/{userId}` | gerekir | Herkese açık profil: e-posta yok; yoksa 404 (US-05, FR-53) |

- `PATCH` alanları: `displayName` (1–60 karakter), `photoUrl` (http/https adresi ya da `null`),
  `bio` (en fazla 500 karakter ya da `null`), `interests` (listenin tamamını değiştirir, en fazla
  20). Aynı kategori iki kez, bilinmeyen kategori ve `beginner`/`intermediate`/`advanced` dışında
  bir seviye 422 döner; 422 alan istekten hiçbir alan kaydedilmez.
- Değişen bio `app.moderation` ile denetlenir (FR-44). İşaretlenirse `bioStatus` `under_review`
  olur; bio sahibine görünmeye devam eder, herkese açık profilde `null` döner (FR-45).
- Öğrenci rozeti (#29), güven puanı ve engelleme (#49) henüz yok: `verifiedStudent` `null`,
  `trust` "New member", `isBlockedByMe` `false` döner.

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
