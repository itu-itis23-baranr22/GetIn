# Deployment (WBS-1.4, #37)

Backend **Render**'da (Docker), veritabanı **Neon**'da (PostgreSQL), web **Vercel**'de çalışır.
Üçü de `main` dalından otomatik güncellenir ve GitHub Actions dakikası harcamaz. Mimari ve
tasarım kararları: Design Specification, Bölüm 7 "Deployment View" (`docs/DesignSpec.md`,
`docs/design-spec` dalı ve `design-spec-v1.0` release'i, #75).

```
Tarayıcı ──HTTPS──> Vercel (web)        Telefon (Expo)
     └──────HTTPS /api/v1──────> Render (FastAPI) ──TLS──> Neon (PostgreSQL)
```

## İlk kurulum

Sıra önemli: Render'a veritabanı adresi, Vercel'e API adresi, Render'a da Vercel adresi lazım.

### 1. Neon (veritabanı)

1. https://neon.tech → GitHub ile giriş → **New project**
   - Name: `getin`, Postgres **16**, Region: **AWS Europe Central (Frankfurt)** (Render ile aynı bölge).
2. **Connection string**'i kopyala (*Pooled connection* kapalı, doğrudan bağlantı). Şuna benzer:
   `postgresql://<kullanıcı>:<şifre>@ep-...eu-central-1.aws.neon.tech/neondb?sslmode=require`
   Bu adres gizli bilgidir; repoya, issue'ya veya mesaja yazılmaz.
3. Tabloları oluşturmaya gerek yok: backend açılırken migration'ları kendisi çalıştırır.

### 2. Render (backend)

1. https://render.com → GitHub ile giriş → repoya erişim izni ver.
2. **New → Blueprint** → repo `GetIn` → Render `render.yaml`'ı okur (`getin-api` servisi).
3. Sorulan değerleri gir:
   | Değişken | Değer |
   |---|---|
   | `DATABASE_URL` | Neon'dan kopyalanan adres |
   | `CORS_ORIGINS` | Şimdilik boş bırak; Vercel adresi belli olunca doldurulacak (adım 4) |
   | `FRONTEND_URL` | Aynı şekilde adım 4'te |
   | `GEMINI_API_KEY` | Rojhat'tan (boş bırakılırsa moderasyon anahtar kelime listesiyle çalışır) |

   `PUBLIC_API_URL` `render.yaml`'da `https://getin-api.onrender.com` olarak gelir; profil
   fotoğraflarının adresi bununla kurulur (#167). Render farklı bir adres verdiyse onu gir.

   `JWT_SECRET` ve `EMAIL_HASH_KEY` Render tarafından rastgele üretilir. **`EMAIL_HASH_KEY`
   sonradan değiştirilmemeli**: değişirse yasaklı ve doğrulanmış okul adresleri tanınmaz.
4. İlk deploy birkaç dakika sürer. Bitince kontrol et:
   - `https://getin-api.onrender.com/health` → `{"status":"ok"}`
   - `https://getin-api.onrender.com/health/db` → `{"status":"ok","database":"reachable"}`
   - `https://getin-api.onrender.com/docs` → Swagger
   (Servis adı alınmışsa Render farklı bir adres verir; aşağıda o adres kullanılır.)

### 3. Vercel (web)

1. https://vercel.com → GitHub ile giriş → **Add New → Project** → `GetIn`.
2. **Root Directory: `web`**. Framework (Vite), kurulum ve build komutları `web/vercel.json`'dan gelir.
3. **Environment Variables**: `VITE_API_URL` = Render adresi (ör. `https://getin-api.onrender.com`).
4. **Settings → Git → Production Branch: `main`**. Deploy et; adres ör. `https://getin.vercel.app`.

### 4. Bağlantıyı tamamla

1. Render → `getin-api` → **Environment**:
   - `CORS_ORIGINS` = Vercel adresi (birden fazlaysa virgülle: `https://getin.vercel.app,https://getin-git-develop-....vercel.app`)
   - `FRONTEND_URL` = Vercel adresi (e-postadaki doğrulama ve şifre sıfırlama linkleri buraya gider)
2. Kaydet → Render yeniden başlatır.
3. Vercel adresini aç: ana sayfa "Backend bağlantısı başarılı" göstermeli.

### 5. Mobil (Hakan, WBS-1.4 / 2.6)

Expo organizasyonu `getin-itu`, Firebase projesi `getin-79da2`, Android paket adı
`edu.itu.getin`. Ayrıntılı adımlar `mobile/README.md` → "Android development ve
preview build" bölümünde.

1. `mobile/` içinde `npx eas-cli init` projeyi `getin-itu` altında bağlar ve
   `app.json`'a `extra.eas.projectId` yazar.
2. Expo panelinde `GOOGLE_SERVICES_JSON` (file) ve `GOOGLE_MAPS_API_KEY` (sensitive)
   değişkenleri `development` ve `preview` ortamlarına girilir.
3. FCM v1 service account JSON `npx eas-cli credentials` ile EAS'e yüklenir. Dosya
   Git'e, sohbete veya loglara girmez.
4. API adresi `eas.json` profillerinde sabit: `EXPO_PUBLIC_API_URL=https://getin-api.onrender.com`.
5. `npx eas-cli build --platform android --profile development` veya `--profile preview`.
   Ücretsiz EAS planındaki build kuyruğu yavaş olabilir; ücretli plan açılmaz.

Backend tarafında push gönderimi `PUSH_SENDER=expo` ile açılır (`render.yaml`).

### 6. E-posta (Brevo)

Okul e-postası doğrulama (FR-07) ve şifre sıfırlama (FR-05) e-posta ile çalışır ve ikisi de Must.
Anahtar girilene kadar production'da **e-posta gönderilmez**. Render'ın ücretsiz katmanı SMTP
portlarını kapattığı için Brevo'nun HTTP API'si kullanılır.

1. https://www.brevo.com → ücretsiz hesap aç. Hesap onayı veya telefon doğrulaması isterse tamamla
   (onaysız hesapta gönderim reddedilir).
2. **Senders, Domains & Dedicated IPs → Senders**: gönderen adresini ekle ve gelen e-postadaki linkle
   doğrula. Gmail gibi ücretsiz bir adres `@brevosend.com` adresine çevrilerek gönderilir; kendi alan
   adınız varsa **Domains**'den doğrulamak spam riskini azaltır.
3. **SMTP & API → API Keys**: yeni anahtar oluştur. Repoya, issue'ya veya mesaja yazılmaz.
4. **Security → Authorized IPs**: bilinmeyen IP'leri engelleme (*Block unknown IP addresses*) **kapalı**
   olsun. Render'ın çıkış IP'si değişebilir; açık olursa istekler reddedilir.
5. Transactional ayarlarında **tıklama takibini (click tracking) kapat**. Açıksa doğrulama ve şifre
   sıfırlama linkleri Brevo'nun adresinden geçebilir; linkteki token üçüncü tarafa gitmesin.
6. Önce yerelde dene (anahtar yalnızca `.env`'de): önce `--sandbox` (gönderilmez, yalnızca istek
   doğrulanır), sonra İTÜ adresine gerçek gönderim. Spam klasörüne ve linkin
   `FRONTEND_URL` ile başladığına (Brevo adresiyle değil) bak.
   ```bash
   python backend/scripts/send_test_email.py --to adres@itu.edu.tr --sandbox
   python backend/scripts/send_test_email.py --to adres@itu.edu.tr
   ```
7. Render → `getin-api` → **Environment**: `BREVO_API_KEY` ve `EMAIL_FROM` (doğrulanan adres). **İkisini
   birlikte** kaydet: anahtar olup adres olmazsa uygulama bilerek açılmaz.
8. Canlıda okul doğrulaması ve şifre sıfırlama e-postasının geldiğini dene.

Hata olursa Render logunda `Brevo refused the email (HTTP …, kod)` görünür:

| Durum | Anlamı |
|---|---|
| 401 `unauthorized` | Anahtar yanlış veya silinmiş ya da IP engeli açık |
| 400 | İstek reddedildi; gönderen adresi doğrulanmamış olabilir |
| 402 / `not_enough_credits` | Günlük sınır doldu veya hesap onay bekliyor |
| 429 | Çok sık istek |
| `Brevo unavailable` | Ağ hatası veya zaman aşımı |

## Günlük kullanım

- **Deploy:** `develop` → `main` PR'ı merge edilince Render ve Vercel kendiliğinden deploy eder.
  Vercel her PR için ayrıca bir önizleme adresi üretir (önizlemenin API'ye erişmesi için adresi
  `CORS_ORIGINS`'e eklenmelidir).
- **Migration:** her backend açılışında `alembic upgrade head` çalışır. Migration hata verirse
  servis açılmaz ve Render önceki sürümü çalıştırmaya devam eder; Render loglarında hata görünür.
- **Geri alma:** Render → Deploys → önceki başarılı deploy → **Rollback**. Vercel → Deployments →
  önceki sürüm → **Promote to Production**. Migration geri alınacaksa önce yerelde
  `alembic downgrade -1` denenir.
- **Loglar:** Render → `getin-api` → Logs. `BREVO_API_KEY` girilene kadar production'da e-posta
  gönderilmez; loga "no email provider configured" uyarısı düşer ve linkteki token gizlenir
  (bkz. adım 6).

## Ücretsiz katman sınırları

| Servis | Sınır | Etkisi |
|---|---|---|
| Render free | 512 MB bellek; bir süre trafik yoksa uyur, ilk istek yavaş açılır | Demodan önce `/health` açılarak uyandırılır (R-11). API'de yerel ML modeli çalıştırılmaz (R-06). |
| Neon free | Sınırlı depolama ve işlem süresi; boştayken askıya alınır | İlk sorgu birkaç saniye gecikebilir. |
| Vercel Hobby | Kişisel kullanım | Ders projesi için yeterli. |

## Yerelde production imajını denemek

```bash
cd backend
docker build -t getin-api-prod .
docker run --rm -p 18080:10000 -e PORT=10000 -e ENVIRONMENT=production \
  -e JWT_SECRET=$(openssl rand -hex 32) -e EMAIL_HASH_KEY=$(openssl rand -hex 32) \
  -e DATABASE_URL=postgresql://<kullanıcı>:<şifre>@host.docker.internal:5432/getin \
  getin-api-prod
curl localhost:18080/health/db
```

`ENVIRONMENT=production` iken `JWT_SECRET` veya `EMAIL_HASH_KEY` varsayılan değerdeyse uygulama
bilerek açılmaz.
