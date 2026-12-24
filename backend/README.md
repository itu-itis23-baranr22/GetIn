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
├── repositories/      # Veritabanı sorguları
├── moderation/        # İçerik moderasyonu (Gemini + anahtar kelime listesi)
├── recommendations/   # Öneri motoru (embedding'ler)
└── listing_ai/        # Açıklamadan ilan formu doldurma (Gemini)
backend/scripts/       # Elle çalıştırılan araçlar: demo seed'i, yapay zekâ değerlendirmeleri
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

Veritabanı imajı `pgvector/pgvector:pg16`'dır (PostgreSQL 16 + pgvector, öneriler için). Daha
önce `postgres:16-alpine` ile oluşturulmuş yerel bir volume varsa, imaj değiştiği için
`docker compose down -v` ile silinip yeniden kurulmalıdır (yerel veri silinir). Docker olmadan
çalışırken PostgreSQL'e pgvector eklentisinin kurulu olması gerekir; migration 0012 onu
`CREATE EXTENSION IF NOT EXISTS vector` ile etkinleştirir. Neon pgvector'ü destekler, ek kurulum
gerekmez.

Production (Render, Neon, Vercel) kurulumu ve deploy akışı: [docs/deployment.md](../docs/deployment.md).
`Dockerfile`'ın varsayılan komutu production içindir (`$PORT`, reload yok); `docker-compose.yml`
geliştirmede bunu `--reload` ile değiştirir.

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
| `0002_listings` | `categories` (10 kategoriyle dolu), `universities`, `listings` (#28) |
| `0003_student_verification` | Okul e-postası doğrulama, şifre sıfırlama, yasaklı adresler (#29) |
| `0004_participation` | Katılım istekleri ve bekleme listesi (#34) |
| `0005_account_deletion` | `users.deleted_at` (US-06) |
| `0006_notifications` | Bildirimler, push token'ları ve push tercihleri (#42) |
| `0007_board_messages` | İlan mesaj panosu (#45) |
| `0008_moderation` | Moderasyon kuyruğu, şikayetler, anahtar kelimeler, işlem kaydı, askıya alma ve kulüpler (#51) |
| `0009_profiles` | `user_interests`; `users`'a `photo_url`, `bio`, `bio_status` (#25) |
| `0010_notification_actor` | `notifications.actor_id`: bildirim metninde ad saklanmaz (#42) |
| `0011_listing_parse_requests` | Açıklamadan ilan formu doldurma isteklerinin günlük sayımı (#48) |
| `0012_recommendation_embeddings` | pgvector eklentisi; `listing_embeddings`, `category_embeddings` (#35) |
| `0013_club_memberships` | Kulüp üyelik istekleri ve `listings.club_id` yabancı anahtarı (#40) |
| `0014_ratings_trust` | Yoklama, puanlar, engelleme ve no-show itirazları (#49) |
| `0015_push_deliveries` | Cihaz bazında Expo gönderimleri ve receipt takibi (#42) |
| `0016_moderation_recheck` | `pending_moderation_checks` (atomik ayırma kirası dahil), `moderation_cases.source` güncellemesi ve genişletilen varsayılan anahtar kelimeler (#112) |
| `0018_min_participants` | `listings.min_participants`, `listings.cancelled_by_system`, bildirim türü `participants_needed` (#171) |

Kategori kimlikleri anahtardan (`key`) `uuid5` ile türetilir
(`app.models.category.category_id_for("hiking")`), bu yüzden her veritabanında aynıdır. Kategori
listesini değiştirmek için yeni bir migration yazın; `0002_listings` listenin kendi kopyasını tutar
ve `app/recommendations/default_categories.py` ile eşitliğini
`tests/backend/listings/test_categories_and_geo.py` denetler. `tests/backend/migrations` zincirin
tamamını SQLite'ta (yabancı anahtar denetimi açık) ileri ve geri çalıştırır.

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
  iş kuralı hatası (422) için `raise field_error("startTime", "start_time_in_past", "…")`;
  `raise validation_failed("interests.1.categoryId", "…")` da aynı 422 gövdesini döner.
- İstek gövdeleri `CamelModel`'den (`app/schemas/common.py`) türeyen şemalardır: alan adları
  camelCase'dir ve NUL karakteri (U+0000) içeren her metin 422 ile reddedilir, çünkü PostgreSQL
  bu karakteri saklayamaz (#88). Yol ve sorgu parametrelerindeki NUL (çözülmüş değerde) de
  `create_app`'te tüm rotalara eklenen `reject_nul_in_parameters` (`app/api/deps.py`) bağımlılığı
  ile aynı 422 yanıtıyla reddedilir (#109); yeni uç noktalar kendiliğinden kapsanır.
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

## Açıklamadan ilan formu doldurma (#48, US-27)

- `POST /api/v1/listings/parse-description` (`{"text": "..."}`, 10–1000 karakter, giriş gerekli)
  Türkçe ya da İngilizce açıklamadan form değerlerini (`ListingDraft`) döner. Hiçbir şey kaydedilmez
  veya yayımlanmaz; organizatör formu gözden geçirip `POST /api/v1/listings` ile yayımlar (FR-42).
- Tek bir Gemini çağrısı (`app/listing_ai/`): JSON şemalı yanıt, temperature 0. Yapay zekâya yalnızca
  açıklama metni gider (NFR-05.3); bugünün tarihi ve iki haftalık takvim İstanbul saatiyle
  talimattadır, göreli tarihler ("bu cumartesi", "yarın") buna göre çözülür (FR-43.2). Hafta
  pazartesi–pazardır (PO kararı, 5 Aralık 2026): "haftaya X" / "next X" bir sonraki takvim
  haftasının X günü, "bu X" / "this X" içinde bulunulan haftanın X günü (geçtiyse bir sonraki X);
  takvimdeki her gün bu adlarla etiketlenir.
- Her değer elle doldurulan formun kurallarından geçer (NFR-17.1); geçmeyen ya da metinde
  yazmayan değer `null` olur ve `unfilledFields`'ta yer alır ("sabah" saat değildir, FR-41.2).
  `description` organizatörün kendi metnidir. Tarih ve saat ayrıca `startDate` ve `startTimeOfDay`
  olarak döner; ikisi de belli ve başlangıç gelecekteyse `startTime` dolar.
- Kullanıcı başına günde 20 istek (İstanbul günü, NFR-15.2): 21. istek yapay zekâya gitmeden
  `429 DAILY_LIMIT_REACHED` ve `Retry-After` (gece yarısına kalan saniye) döner. Yapay zekâya giden
  her istek sayılır, başarısız olanlar da. Sayım `listing_parse_requests` tablosunda tutulur (metin
  saklanmaz); önceki günlerin satırları her yeni istekte, kullanıcının satırları hesap silmede
  silinir.
- API anahtarı yoksa ya da Gemini hata verirse, zaman aşımına uğrarsa, yanıtı engellerse veya
  geçersiz JSON dönerse `503 AI_SERVICE_UNAVAILABLE` döner; form elle doldurulur (NFR-11).
- Yapay zekâ değerlendirmesi (pytest dışında, gerçek servisle):
  `python backend/scripts/eval_listing_extraction.py [--verbose]`. Örnekler
  `tests/backend/listing_ai/samples.json`'da (42 örnek, TR ve EN); doğru doldurulan alan oranı
  (FR-41.1, ≥ %80), alan bazında doğruluk, başlık uygunluğu, `unfilledFields` doğruluğu, süre p90
  (NFR-07, ≤ 5 sn) ve talimat gömülü örneklerde talimatsız hâlle aynı sonuç oranı (NFR-17.2,
  ≥ %95) yazdırılır. Ortak seçenekler ve son sonuçlar için "Yapay zekâ değerlendirmesi (#53)".

- API: http://localhost:8000
- Swagger dokümantasyonu: http://localhost:8000/docs
- `GET /health` → uygulama ayakta mı
- `GET /health/db` → veritabanına erişilebiliyor mu (erişilemezse 503)

## Profil (#25)

| Uç nokta | Giriş | Açıklama |
|---|---|---|
| `GET /api/v1/users/me` | gerekir | Kendi profilim: e-posta, bio ve `bioStatus` dahil |
| `PATCH /api/v1/users/me` | gerekir | Yalnızca gönderilen alanlar değişir (US-04) |
| `GET /api/v1/users/{userId}` | gerekir | Herkese açık profil: e-posta yok; yoksa ya da hesap silinmişse 404 (US-05, FR-53) |

- `PATCH` alanları: `displayName` (1–60 karakter), `photoUrl` (http/https adresi ya da `null`),
  `bio` (en fazla 500 karakter ya da `null`), `interests` (listenin tamamını değiştirir, en fazla
  20). Aynı kategori iki kez, bilinmeyen kategori ve `beginner`/`intermediate`/`advanced` dışında
  bir seviye 422 döner; 422 alan istekten hiçbir alan kaydedilmez.
- Değişen bio `app.moderation` ile denetlenir (FR-44). İşaretlenirse `bioStatus` `under_review`
  olur, moderasyon kuyruğuna girer ve yazara `content_under_review` bildirimi gider; bio sahibine
  görünmeye devam eder, herkese açık profilde `null` döner (FR-45).
- İncelemedeki bio düzenlense de incelemede kalır (ilanlardaki gibi), yalnızca moderatör
  kararıyla çıkar. Bio tamamen silinirse (`null`) durum `visible` olur ve açık kaydı kapanır.
- Moderatör kararı (`POST /moderation/cases/{id}/decision`, içerik id'si = kullanıcı id'si):
  `restore` bio'yu yeniden gösterir, `remove` bio'yu siler ve `bioStatus`'u `removed` yapar;
  yazara gerekçeli bildirim gider (FR-49). Yazar sonra yeni bir bio yazabilir, o da denetlenir.
- `verifiedStudent` okul doğrulamasından (#29) gelir. Güven puanı ve engelleme (#49) henüz yok:
  `trust` "New member", `isBlockedByMe` `false` döner.
- Hesap silinince (US-06) fotoğraf, bio ve ilgi alanları da silinir; incelemedeki bio'nun açık
  kaydı kapanır.
- Kategori listesi (`GET /api/v1/categories`): bkz. İlanlar.

## Okul e-postası doğrulama, şifre sıfırlama, yasaklı adresler (#29, US-32, US-44)

- `POST /api/v1/users/me/student-verification` okul adresine 24 saat geçerli link gönderir;
  `POST /api/v1/student-verification/confirm` (giriş gerekmez) linkteki token'ı onaylar.
- `POST /api/v1/auth/password-reset/request` her zaman 202 döner; link 1 saat geçerli ve tek
  kullanımlık. `POST /api/v1/auth/password-reset/confirm` şifreyi değiştirir ve mevcut oturumları kapatır.
- `GET /api/v1/universities` herkese açık; `/api/v1/moderation/university-domains` moderatörlere.
- Linklerdeki token'ların yalnızca SHA-256 hash'i, okul adreslerinin ve yasaklı adreslerin
  yalnızca HMAC'i saklanır (`security.email_fingerprint`).
- E-postalar `app/services/email.py`'deki `EmailSender` üzerinden gider. `BREVO_API_KEY` varsa
  Brevo'nun HTTP API'siyle gönderilir; yoksa `ConsoleEmailSender` linki loga yazar (production'da
  token gizlenir). Hata isteği bozmaz; loga yalnızca HTTP durumu ve Brevo'nun hata kodu düşer.
  Deneme: `python backend/scripts/send_test_email.py --to adres [--sandbox]`.
- Kullanıcı banlama #51'de gelecek; o, `services.bans.ban_addresses(db, user)` çağırır.

## Katılım ve bekleme listesi (#34)

- `POST /api/v1/listings/{id}/join-requests`: onay gerekiyorsa `pending`, açık ilanda `approved`,
  doluysa `waitlisted`. Organizatör `/join-requests/{id}/approve|reject|remove`, başvuran
  `/withdraw` ve `/offer/accept|decline` kullanır. Listeler: `GET /listings/{id}/join-requests`
  (organizatör), `GET /listings/{id}/participants`, `GET /users/me/join-requests`.
- Kapasite = organizatör + onaylılar + aktif teklifler. Değiştiren her işlem ilan satırını
  `SELECT ... FOR UPDATE` ile kilitler; son yerler için gelen eşzamanlı istekler sıraya girer.
- Boşalan yer bekleme listesindeki ilk kişiye teklif edilir (2 saat; başlangıca 3 saatten az
  kaldıysa 30 dakika; en geç başlangıç). Zaman aşımları her katılım işleminde işlenir;
  `participation_service.refresh_due_listings()` periyodik görevden çağrılmak içindir (#42).
- Başlangıca 24 saatten az kala ayrılmak `lastMinuteCancellation` olarak kaydedilir (FR-26).

## Öneriler (#35, US-26)

- `GET /api/v1/recommendations` (giriş gerekli): en fazla 10 yaklaşan ilan (`ListingSummary`),
  ilgi alanlarına ve onaylı katıldığı ilanlara benzerliğe göre. Hiç onaylı katılımı olmayan
  kullanıcıda `basis: "interests"` (FR-40), olanda `"interests_and_history"`. İlgi alanı yoksa
  (UC-16 E1) ya da uygun ilan yoksa (E2) `items` boş döner.
- Uygunluk (FR-39.2) SQL'de: `participation_service.joinable_conditions` (katılım isteğinin
  kuralları: görünür, başlamamış, kendi ilanı değil, aktif ya da reddedilmiş isteği yok, kitlesine
  giriyor: doğrulanmış öğrenci, tek üniversite, kulüp üyesi) ve yalnızca `open` (dolu ilan
  önerilmez). Engelleme (FR-38) #49 ile eklenecek.
- Sıralama `app/services/recommendations.py`'de. Kullanıcı vektörü, ilgi alanı kategorilerinin
  vektörleri ile onaylı katılımların embedding'lerinden (`HISTORY_WEIGHT`) hesaplanır.
  PostgreSQL'de pgvector ile tek sorgu yapılır:
  `ORDER BY embedding <=> :user_vector, start_time, id LIMIT 10`. SQLite'ta (testler) aynı adaylar
  `RecommendationService.rank` ile sıralanır. Embedding'i olmayan ilanlar, ilgi alanı
  kategorisindeyse sona, başlangıç sırasıyla eklenir.
- Yalnızca `GEMINI_EMBEDDING_MODEL`'in vektörleri kullanılır (kategori, ilan ve geçmiş). Model
  değişince eski modelin vektörleri, arka plan görevi onları yeni modelle yeniden üretene kadar
  yokmuş gibi sayılır; iki modelin vektörleri hiç karşılaştırılmaz.
- Embedding'ler istek başına değil, arka plan görevinde hesaplanır
  (`app/services/listing_embeddings.py`). Her turda embedding'i olmayan, başka modelle üretilmiş
  ya da metni değişmiş (`text_hash`) en fazla 100 görünür ilan embed edilir; eksik kategori
  vektörleri de üretilir. Embedding satırına okunan ilanın `updated_at`'i yazılır: moderasyon
  sürerken çalışan bir tur, sonra commit olan düzenlemenin yeniden embed edilmesini engellemez.
  Yapay zekâya yalnızca kategori, başlık ve açıklama gider (NFR-05.3). Servis yoksa ya da hata
  verirse ilan etkilenmez ve sonraki turlarda yeniden denenir. Art arda hatalarda yalnızca bu adım
  geri çekilir: n. hatadan sonra 2^(n-1) tur atlanır (en çok 16; varsayılan 30 sn aralıkla 8
  dakika), kota aşımında (HTTP 429) on katı (en çok 120 tur, 1 saat). Hatasız bir tur sayacı
  sıfırlar; diğer arka plan işleri her turda çalışır. Vektörler `vector(768)` sütunlarında durur;
  `EMBEDDING_DIMENSIONS` 768'den farklıysa saklanmaz.
- Demo verisi: `python backend/scripts/seed_demo.py`. 4 kullanıcı (ilgi alanlarıyla, biri
  geçmişli, biri ilgi alanısız), 2 organizatör ve 10 kategoride 20 Türkçe ve İngilizce ilan
  yazar. Tekrar çalıştırılabilir; yalnızca yerel veritabanına yazar (`--allow-remote` ile başka
  bir veritabanına da). Seed kullanıcılarının yereldeki şifresi `seed-pass-123`. Bu şifre herkese
  açık olduğundan uzak veritabanında `SEED_DEMO_PASSWORD` ortam değişkeni (en az 12 karakter)
  zorunludur. Embedding'leri çalışan API'nin arka plan görevi hesaplar.
- Yapay zekâ değerlendirmesi (pytest dışında, gerçek servisle):
  `python backend/scripts/eval_recommendations.py`. Seed verisini bellek içi veritabanına yazar,
  gerçek embedding'leri üretir ve her seed kullanıcısının ilk 5 önerisinden ilgi alanıyla eşleşen
  oranı yazdırır (FR-39.1: ≥ %70); ayrıca her kategori için tek ilgi alanlı bir değerlendirme
  kullanıcısıyla precision@1, R-precision@5 ve ilgi alanı kapsamı (ek embedding yok). Ortak
  seçenekler için "Yapay zekâ değerlendirmesi (#53)".

## Bildirimler ve arka plan görevi (#42)

- Her olay (istek, onay, ret, bekleme listesi, teklif, ilan değişikliği/iptali, hatırlatma, …)
  `notifications` tablosuna Türkçe bir bildirim yazar; değişiklikle aynı işlemde kaydedilir.
  Başka kullanıcının adı metinde saklanmaz (`actor_id`); uygulama içi bildirim okunurken eklenir.
  Uç noktalar: `GET /api/v1/notifications`, `POST /notifications/{id}/read`,
  `POST /notifications/read-all`, `GET|PUT /users/me/notification-preferences`,
  `POST|DELETE /users/me/push-tokens`.
- Expo gönderimini `PUSH_SENDER=expo` ile açın. Varsayılan `logging` modu yerel geliştirme
  içindir. Ek Expo push güvenliği açıksa `EXPO_PUSH_ACCESS_TOKEN` gerekir.
  Expo gönderimi başlatılmış bildirimler, `logging` moduna geçilirse bekler. İşleme
  `expo` modu açıldığında devam edilir.
- Arka plan görevi cihaz başına gönderim durumunu saklar ve geçici hataları yeniden dener.
  Expo ticket'ları 15 dakika sonra receipt ile kontrol edilir. Geçersiz token yalnızca kayıt
  sahibi ve gönderim sırasında okunan kayıt zamanı hâlâ eşleşiyorsa kaldırılır.
- Expo'ya genel bir bildirim gönderilir. Etkinlik ayrıntıları, kullanıcı giriş yaptıktan sonra
  uygulama içi bildirimlerden okunur.
- Arka plan görevi (`app/services/jobs.py`) uygulama çalışırken 30 saniyede bir zaman aşımlarını,
  hatırlatmaları (24 ve 2 saat kala), puanlama pencerelerini, push'ları, öneri embedding'lerini
  ve anahtar kelime yedeğiyle yayınlanan içeriklerin AI yeniden kontrollerini (#112) işler.
  `BACKGROUND_JOBS_ENABLED=false` ile kapatılır; testler kapatır ve gerektiğinde `jobs.run_once()`
  ile elle çalıştırır.
- Testlerdeki SQLite veritabanı yabancı anahtarları denetler (`PRAGMA foreign_keys=ON`,
  `tests/backend/conftest.py`), PostgreSQL gibi.

## Mesaj panosu (#45)

- `GET|POST /api/v1/listings/{id}/messages`, `DELETE /api/v1/listings/{id}/messages/{messageId}`.
  Yalnızca organizatör ve onaylı katılımcılar (`BOARD_ACCESS_DENIED`).
- Mesajlar eskiden yeniye döner; istemci `after` = son aldığı mesajın id'si ile en fazla 10
  saniyede bir yoklar (FR-31). Yazarken ilan satırı kilitlenir ve her mesaj kesin artan bir
  zaman alır, böylece yoklama hiçbir mesajı atlamaz.
- Her mesaj moderasyondan geçer; işaretlenen mesajı yalnızca yazarı görür, diğerleri `body: null`.
- Diğer üyelere `new_message` bildirimi gider; okunmamış biri varken yenisi eklenmez.
- Yazar kendi mesajını, organizatör her mesajı silebilir (FR-32). Hesap silinince mesaj kalır,
  `author: null` olur (FR-06).

## Kulüpler (#40)

| Uç nokta | Kim | Açıklama |
|---|---|---|
| `GET /clubs?q=&universityId=` | herkes | Aktif kulüpler, ada göre; arama Türkçe harfe duyarsız (FR-17) |
| `GET /clubs/{id}` | herkes | Kulüp sayfası: açıklama, üye sayısı, bakanın rolü ve son isteği |
| `GET /listings?clubId=` | herkes | Yaklaşan resmi etkinlikler (FR-17.1); keşif aramasının (#33) `clubId` filtresi |
| `POST /clubs/{id}/membership-requests` | giriş | Üyelik isteği; yöneticilere bildirim gider (FR-17.2, FR-27.1) |
| `GET /clubs/{id}/membership-requests` | yönetici | İstekler, en eski önce (`status` filtresi) |
| `POST …/membership-requests/{id}/accept`, `/reject` | yönetici | Karar (FR-15.1) |
| `GET /clubs/{id}/members` | giriş | Önce yöneticiler, sonra katılma tarihine göre |
| `PATCH`, `DELETE /clubs/{id}/members/{userId}` | yönetici | Rol değiştirme, çıkarma (FR-15.2, FR-15.3) |
| `DELETE /clubs/{id}/members/me` | üye | Kulüpten ayrılma |

- Resmi etkinlik: `POST /listings` gövdesinde `clubId`; yalnızca kulübün yöneticisi yayımlar (FR-16.1,
  diğerleri 403). `audience: club_members` yalnızca `clubId` ile olur ve üye olmayanın isteği `403
  RESTRICTED_LISTING` alır (FR-16.2). `clubId` ve üyelere açık olma düzenlemeyle değişmez.
- Yalnızca kulübün üniversitesinde doğrulanmış öğrenci yönetici yapılabilir (`409
  NOT_VERIFIED_STUDENT`; UT-05, FR-14.1, #110).
- Son yönetici ayrılamaz, çıkarılamaz, rolü düşürülemez (`409 LAST_ADMIN`, FR-15.5). Hesabını silerse
  kulübün üniversitesinde doğrulanmış en eski üye yönetici olur; böyle bir üye yoksa kulüp kapanır
  (`rejected`, görünmez).
- Ayrılan veya çıkarılan üyenin üyelere açık yaklaşan etkinliklerdeki cevaplanmamış istekleri ve
  teklifleri cezasız düşer; onaylı katılımı kalır.
- Kilit sırası kullanıcı → kulüp → ilan → üye satırı / mesaj / bekleyen moderasyon kontrolüdür
  (`app/services/club_service.py`, `app/services/moderation_recheck.py`). Eşzamanlılık testleri
  `TEST_DATABASE_URL` ile PostgreSQL'de çalışır (`tests/backend/clubs/`, `tests/backend/account/`,
  `tests/backend/moderation_panel/`).

## Moderasyon paneli (#51)

- `POST /api/v1/reports`: ilan, mesaj veya kullanıcı şikayeti (aynı hedefe ikinci şikayet 409).
- `POST /api/v1/clubs`: doğrulanmış öğrenci, doğrulandığı üniversitede kulüp başvurusu yapar
  (diğerleri `403 NOT_VERIFIED_STUDENT`); kulüp `pending` olarak kuyruğa girer.
  `GET /clubs/{id}`: aktif kulüp herkese, bekleyen veya reddedilen kulüp yalnızca başvurana ve
  moderatörlere görünür. Aynı üniversitede aynı adla tek açık kulüp olur (`name_key`).
  Üyelik ve resmi etkinlikler: bkz. Kulüpler.
- Moderatörlere: `GET /moderation/queue` (şikayetler, işaretlenen içerik ve kulüp başvuruları,
  en eski önce), `POST /moderation/cases/{id}/decision` (`restore` / `remove`, gerekçe zorunlu),
  `POST /moderation/club-requests/{clubId}/decision` (`approve` / `reject`; retta gerekçe
  zorunlu, onayda başvuran ilk kulüp yöneticisi olur),
  `PUT /moderation/users/{id}/suspension` (süreli askı, ban; kullanıcı hakkındaki açık
  şikayetler kapanır), `POST /moderation/users/{id}/reinstatement` (gerekçeyle yeniden açma),
  `GET|POST|DELETE /moderation/keywords`, `GET /moderation/audit-log`.
- Kuyruk ve anahtar kelimeler veritabanında: `get_moderation_service` her istekte
  `DbModerationQueue`, `DbKeywordStore` ve `DbPendingModerationStore` ile kurulur; işaretlenen
  ya da yeniden kontrol bekleyen içerik değişiklikle aynı işlemde yazılır. Testler yalnızca
  Gemini'yi kapatır (`get_text_classifier` → `None`).
- Anahtar kelime yedeği ve AI yeniden kontrolü (#112 — **PO decision, 9 Dec 2026**: önce yayınla,
  sonra yeniden kontrol et): Sınıflandırıcı tanımlı ama o an erişilemezken (zaman aşımı, 429,
  5xx, geçersiz yanıt) içerik (ilan, pano mesajı, biyografi) anahtar kelime listesiyle denetlenir
  ve işaretlenmezse bekletilmeden yayınlanır; türü ve kimliğiyle `pending_moderation_checks`
  tablosuna (içerik başına tek kayıt) eklenir. `GEMINI_API_KEY` boşken (yalnız anahtar kelime
  modu) bekleme kaydı eklenmez. `jobs.run_once` içindeki yeniden kontrol adımı
  (`app/services/moderation_recheck.py`, aynı `listing_embeddings.Backoff` ile) tur başına en
  fazla 50 bekleyen kaydı ve toplam 60 sn süre sınırında işler; her öğeyi Gemini çağrısından önce
  `FOR UPDATE SKIP LOCKED` ve 120 sn kiralama süresiyle (`claimed_until`) atomik olarak ayırarak
  eşzamanlı worker'ların aynı öğe için fazladan kota tüketmesini önler (servis hatasında kira
  hemen serbest bırakılır, beklenmedik kesintide süre sonunda devralınır), silinmiş/kaldırılmış
  içeriği atlar; karar yazarken önce hedef satırı (`FOR NO KEY UPDATE`), sonra bekleyen satırı
  (`FOR UPDATE SKIP LOCKED`) kilitleyerek metni yeniden doğrular; işaretlenen içerik taze
  `clock.now()` ile doğrudan işaretlemeyle aynı yoldan geçer (FR-45 görünürlüğü, `gemini_recheck`
  kaynaklı kuyruk kaydı ve yazara bildirim). İlan düzenlemesinde (`update_listing`) satır kilidi
  sonrası birleşik metin sınıflandırılan metinle uyuşmuyorsa (eşzamanlı başka bir PATCH metin
  alanı değiştirdiyse) eski karar yazılmaz, güncel metin yeniden sınıflandırılır.
- Moderasyon kaynağı (#112): her otomatik işaretleme kararı kaynağını saklar (`gemini`,
  `keyword_fallback`, `gemini_recheck`) ve `GET /moderation/queue` yanıtındaki `QueueItem.source`
  alanında döndürür (şikayet, kulüp başvurusu ve itirazlarda `null`). Yedek kullanım sayısı istek
  yolunda `COUNT(*)` çalıştırmadan, bekleyen kontrol sayısı yalnızca arka plan adımında `INFO`
  düzeyinde kişisel veri olmadan loglanır (NFR-05).
- Askıya alınan veya banlanan kullanıcı giriş yapamaz (`403 ACCOUNT_SUSPENDED`), açık oturumları
  da reddedilir; yaklaşan ilanları iptal edilir. Başkalarının etkinliği başladığında hâlâ askıda
  olacaksa yeri bekleme listesine teklif edilir. Ban'de adresleri yasaklı listesine girer,
  yeniden açınca çıkar.
- Her moderatör işlemi (alan adı ekleme/silme dahil) `moderator_actions`'a yazılır (NFR-20).

## Yoklama, puanlama, güven puanı ve engelleme (#49)

Kurallar `services/rating_service.py` (yoklama, puan, itiraz) ve `services/trust_service.py`
(güven puanı, rozet, engelleme) başındaki yorumlarda. E = etkinliğin bitişi (başlangıç + süre):

- E'de ilan `completed` olur, organizatöre yoklama hatırlatması gider (arka plan görevi; uç
  noktalar da ilanı tamamlar). E – E+24 sa: `PUT /listings/{id}/attendance` (yalnızca
  organizatör; dışında `409 ATTENDANCE_WINDOW_CLOSED`). No-show işaretlenen kullanıcıya itiraz son
  tarihiyle bildirim gider. İşaretlenmeyenler E+24 sa'te gelmiş sayılır.
- E+24 sa – E+72 sa: puanlama penceresi. `GET /listings/{id}/ratings/mine` (puanlayabileceğim
  katılımcılar), `POST /listings/{id}/ratings` (`NOT_AN_ATTENDEE`, `ALREADY_RATED`,
  `RATING_WINDOW_CLOSED`). Katılımcılar: organizatör ve no-show olmayan onaylı katılımcılar.
- No-show itirazı: `POST /listings/{id}/no-show-dispute`, pencere kapanana kadar bir kez; kuyruğa
  `no_show_dispute` olarak girer. Moderatör `POST /moderation/disputes/{id}/decision` ile kabul
  eder (no-show `attended` olur) veya reddeder. Organizatör işaretlemeyi düzeltirse bekleyen
  itiraz kabul sayılır.
- Güven puanı saklanmaz, her okumada hesaplanır: penceresi kapanmış puanların ortalaması - 0.5 ×
  no-show - 0.25 × (katılımcının son dakika iptali + organizatörün geç iptali), 0 – 5, bir
  ondalık. 3 puandan az: `score: null`, `isNewMember: true`. Son 90 günde 3+ olay:
  `oftenCancels`. Ceza değerleri Software Design Report'ta sabitlenecek; değişirse
  `trust_service`'teki sabitler değişir. Puan, kullanıcı özetinin olduğu her yerde
  (`api/user_views.user_summary`) ve profillerde döner.
- Engelleme: `PUT|DELETE /users/{id}/block` (idempotent), `GET /users/me/blocks`. Engellenen,
  engelleyenin ilanlarını keşifte ve önerilerde görmez; iki taraf da birbirinin etkinliğine istek
  gönderemez (`403 BLOCKED`). Ortak katılımlar kalır. `PublicProfile.isBlockedByMe`.

## Yapay zekâ değerlendirmesi (#53)

Üç bileşen pytest dışında, gerçek Gemini servisiyle ölçülür; yöntem, son sonuçlar, istek sayısı
ve maliyet `docs/ai-evaluation.md`'de, ham sonuçlar `docs/ai-evaluation/*.json`'dadır.

- `python backend/scripts/eval_moderation.py`: `tests/backend/ai_eval/moderation_samples.json`
  (128 etiketli metin, TR ve EN) Gemini sınıflandırıcısından ve anahtar kelime yedeğinden ayrı
  ayrı geçer; "not safe" için precision, recall, F1 (FR-44: ≥ %80 / ≥ %70), sınıf matrisi, grup
  bazında hatalar ve NFR-17.2 yazdırılır. `--groups borderline,injection` yalnızca bu grupları
  (ve talimatlı örneklerin taban metinlerini) çalıştırır.
- `eval_listing_extraction.py` ve `eval_recommendations.py`: yukarıdaki bölümlerde.
- Ortak seçenekler: `--runs N` (tekrar sayısı; ortalama ve standart sapma yazdırılır),
  `--output FILE` (JSON, her koşudan sonra yazılır), `--env-file PATH` (anahtarı başka bir `.env`
  dosyasından okur; anahtar ekrana basılmaz), `--limit N` (ilk N örnek), `--max-requests N`
  (istek bütçesi, yeniden denemeler dahil; aşılacaksa istek atmadan durur), `--mock` (yapay zekâ
  servisi olmadan, beklenen cevaplarla; script'i sınar, modeli değil).
- Yalnızca `eval_listing_extraction.py`: `--ids tr-17,en-17` yalnızca bu örnekleri (ve talimatlı
  örneklerin taban metinlerini) çalıştırır; `--rescore FILE` daha önce `--output` ile yazılmış
  cevapları güncel beklenen değerlerle yeniden puanlar (istek atmaz, dosyayı değiştirmez).
- Servis hatası (429, 5xx, zaman aşımı) arka plan görevinin `Backoff`'uyla en çok 3 kez yeniden
  denenir; art arda 5 örnek cevapsız kalırsa koşu durur. Süre (NFR-07) yalnızca cevap gelen
  isteğin süresidir. `AI_EVAL_LEDGER=FILE` ile her istek dosyaya da yazılır (koşular arası sayım).
- `GEMINI_API_KEY` yoksa script'ler açıklamayla çıkar (çıkış kodu 2). `--mock` modu
  `tests/backend/ai_eval/test_eval_scripts.py`'de test edilir.

## Ayarlar

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg://getin:getin@localhost:5432/getin` | `postgres://` / `postgresql://` otomatik olarak psycopg sürücüsüne çevrilir (Neon, Render ve docker-compose adresleri olduğu gibi kullanılabilir) |
| `JWT_SECRET` | `change-me` | JWT imza anahtarı. `ENVIRONMENT=production` iken varsayılan değerle uygulama açılmaz |
| `EMAIL_HASH_KEY` | `change-me-email-hash-key` | Okul e-postası ve yasaklı adres hash'lerinin (HMAC) anahtarı. Değişirse eski kayıtlar eşleşmez; production'da varsayılan değerle uygulama açılmaz |
| `FRONTEND_URL` | `http://localhost:5173` | E-postadaki linklerin açılacağı istemci adresi (`/verify-student?token=…`, `/reset-password?token=…`) |
| `BREVO_API_KEY` | (boş) | Brevo API anahtarı; boşsa e-posta gönderilmez (bkz. yukarısı) |
| `EMAIL_FROM` | (boş) | Brevo'da doğrulanmış gönderen adresi. Anahtar varken boşsa uygulama açılmaz |
| `EMAIL_FROM_NAME` | `GetIn` | Gönderen adı |
| `EMAIL_TIMEOUT_SECONDS` | `10` | Brevo isteğinin zaman aşımı (saniye) |
| `BACKGROUND_JOBS_ENABLED` | `true` | Arka plan görevi (zaman aşımları, hatırlatmalar, push) |
| `BACKGROUND_JOBS_INTERVAL_SECONDS` | `30` | Arka plan görevinin çalışma aralığı |
| `ACCESS_TOKEN_TTL_HOURS` | `24` | Oturum süresi (NFR-03) |
| `BCRYPT_ROUNDS` | `10` | bcrypt maliyeti (testlerde 4); farklı maliyetli eski hash başarılı girişte yenilenir (#163) |
| `CORS_ORIGINS` | `http://localhost:5173,http://localhost:8081,http://localhost:19006` | Virgülle ayrılmış izinli kaynaklar (web + Expo) |
| `ENVIRONMENT` | `development` | |
| `GEMINI_API_KEY` | (boş) | İçerik moderasyonu, öneriler ve açıklamadan ilan formu; boşsa moderasyon yalnızca anahtar kelime listesini, öneriler kategori yedeğini kullanır, form doldurma 503 döner |
| `GEMINI_MODERATION_MODEL` | `gemini-3.5-flash-lite` | Moderasyonda kullanılan Gemini modeli |
| `MODERATION_TIMEOUT_SECONDS` | `10` | Gemini isteğinin zaman aşımı (saniye); en az 10 |
| `GEMINI_EMBEDDING_MODEL` | `gemini-embedding-001` | Önerilerde kullanılan Gemini embedding modeli; değişince embedding'ler arka plan görevinde yeniden hesaplanır |
| `EMBEDDING_DIMENSIONS` | `768` | Embedding vektörünün boyutu; veritabanı sütunu `vector(768)` olduğu için 768 kalmalı |
| `EMBEDDING_TIMEOUT_SECONDS` | `10` | Embedding isteğinin zaman aşımı (saniye); en az 10 |
| `GEMINI_EXTRACTION_MODEL` | `gemini-3.5-flash-lite` | Açıklamadan ilan formu doldurmada kullanılan Gemini modeli |
| `EXTRACTION_TIMEOUT_SECONDS` | `10` | Form doldurma isteğinin zaman aşımı (saniye); en az 10 (Gemini API'nin alt sınırı) |

## Test ve lint

Repo kökünden:

```bash
pip install -r backend/requirements-dev.txt
python -m pytest tests/backend
cd backend && ruff check . ../tests/backend && ruff format --check . ../tests/backend
```

API testleri gerçek PostgreSQL yerine bellek içi SQLite kullanır, bu yüzden veritabanı kurmadan çalışır.
Testler `.env`'de anahtar olsa da yapay zekâ servisine gitmez (`tests/backend/conftest.py`
`GEMINI_API_KEY`'i boşaltır).

Önerilerin pgvector sorgusunu da denemek için PostgreSQL (pgvector'lü) adresi verin; test kendi
geçici şemasını kurar ve sonunda siler, mevcut tablolara dokunmaz. Adres verilmezse bu testler
atlanır:

```bash
TEST_DATABASE_URL=postgresql+psycopg://getin:getin@localhost:5432/getin python -m pytest tests/backend/recommendations_api/test_pgvector.py
```
