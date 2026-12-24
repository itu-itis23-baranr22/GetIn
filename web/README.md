# GetIn Web

Vite + React + TypeScript web istemcisi. Arayüz Tailwind CSS v4 ve shadcn/ui tarzı bileşenlerle, yönlendirme React Router ile yapılır.

## Gereksinimler

- Node.js **22.22.2+ ya da 24.15+**. Vite 8 22.12+ ister; testlerdeki jsdom 31 ve undici daha yenisini
  ister, eski sürümde `npm test` başlamaz.

## Çalıştırma

Docker ile (repo kökünden):

```bash
docker compose up web
```

Yerelde:

```bash
cd web
npm ci
npm run dev        # http://localhost:5173
```

API adresi `VITE_API_URL` ortam değişkeninden okunur (varsayılan `http://localhost:8000`, sonuna `/api/v1` eklenmez).
Backend uçları `/api/v1` altındadır (`API_PREFIX`, `src/lib/env.ts`); `/health` bunun dışındadır.

## Komutlar

| Komut | Açıklama |
|---|---|
| `npm run dev` | Geliştirme sunucusu |
| `npm run build` | Tip kontrolü (`tsc -b`) + üretim derlemesi |
| `npm run lint` | ESLint |
| `npm test` | Vitest testlerini bir kez çalıştırır (CI için) |
| `npm run test:watch` | Vitest izleme modu |

## Klasör yapısı

```
src/
  pages/        Rota başına bir sayfa bileşeni (HomePage, LoginPage, RegisterPage, ProfilePage …)
  components/   Tekrar kullanılan UI bileşenleri (shadcn/ui bileşenleri de ui/ altına)
  layouts/      Sayfa iskeletleri (MainLayout: navbar + içerik + footer)
  routes/       Rota tanımları (routes.tsx), ProtectedRoute ve GuestRoute
  auth/         Oturum durumu: AuthProvider, useAuth
  hooks/        Özel React hook'ları (useTheme, useApiHealth …)
  lib/          API istemcisi (api.ts), oturum saklama (auth-storage.ts), auth uçları (auth-api.ts),
                hata ayrıştırma (problem.ts), form doğrulama (validation.ts), ortam değişkenleri (env.ts)
  mocks/        MSW mock handler'ları — #20 (WBS-1.2)
  assets/       Görseller, fontlar
  test/         Vitest kurulumu (setup.ts) ve test yardımcıları (utils.tsx)
```

## Arayüz ve tema

- Renkler, yuvarlaklık ve fontlar `src/index.css` başındaki **tasarım token'larında** tutulur
  (`--primary`, `--background`, `--card` …). Bileşenlerde `bg-primary`, `text-muted-foreground`
  gibi anlamsal Tailwind sınıfları kullanılır; renk değiştirmek için yalnızca token'ları düzenleyin.
- **Koyu tema varsayılandır.** Açık tema `<html>` üzerindeki `light` sınıfıyla açılır; navbar'daki
  düğme (`ThemeToggle`, `useTheme`) bunu değiştirir ve seçimi `localStorage`'da (`getin-theme`) saklar.
  `index.html` içindeki küçük script kayıtlı temayı sayfa çizilmeden uygular (titremeyi önler).
- Başlıklarda Fraunces (serif), gövdede Inter kullanılır (`@fontsource-variable`).
- **Hareket** de `src/index.css`'teki token'lardan gelir: sonradan beliren kutu `animate-enter`, diyalog
  `animate-modal`, arkasındaki perde `animate-fade`, rozet `animate-pop`. İşletim sisteminde "hareketi azalt"
  açıksa hepsi kendiliğinden yalnızca belirmeye döner. Sık yenilenen listelere (keşif, moderasyon) eklemeyin.
- Yeni shadcn/ui bileşeni eklemek için `components.json` hazırdır: `npx shadcn@latest add <bileşen>`
  (bileşenler `src/components/ui/` altına gelir).
- Arayüz metinleri İngilizcedir.

## Kimlik doğrulama

- `AuthProvider` (`src/auth/`) uygulamayı sarar; `useAuth()` ile `status` (`loading` | `authenticated` |
  `anonymous`), `user`, `signIn`, `signUp` ve `signOut` kullanılır.
- Giriş/kayıt yanıtındaki token hem bellekte hem `localStorage`'da (`getin-auth`) saklanır; depolama
  kapalıysa (gizli sekme vb.) oturum sayfa açık kaldığı sürece bellekte çalışır. Sayfa yenilenince
  `GET /users/me` ile doğrulanır.
- `apiFetch` kayıtlı token varsa isteğe `Authorization: Bearer` ekler. Backend hataları
  (`application/problem+json`) `@/lib/problem` ile ayrıştırılır: `errorMessage`, `fieldErrorMap`.
- Rotalar:
  - `/login`, `/register`, `/forgot-password`: yalnızca giriş yapmamışlar için (`GuestRoute`).
  - `/profile` (kendi profilin), `/profile/edit` (profil düzenleme) ve `/users/:userId` (başkasının
    herkese açık profili): yalnızca girişliler için (`ProtectedRoute`; girişten sonra istenen sayfaya
    dönülür). Kendi kimliğinle `/users/:userId` açarsan `/profile`'a yönlendirilirsin.
  - `/reset-password?token=…`: e-postadaki şifre sıfırlama bağlantısı (backend `FRONTEND_URL` + bu yol);
    oturum açık olsun olmasın açılır. `/privacy`: kayıt ekranından bağlanan gizlilik bildirimi (herkese açık).
  Yeni korumalı sayfa eklemek için rotayı `routes.tsx` içinde `ProtectedRoute` altına koyun.
- Profil düzenleme: `PATCH /users/me` ile yalnızca değişen alanlar gider; `interests` gönderilirse listenin
  tamamı değişir. Kategoriler `GET /categories`'den gelir, aynı kategori iki kez seçilemez (en fazla 20).
  Yanıttaki kullanıcı `useAuth().updateUser` ile oturuma yazılır. İncelemedeki bio (`bioStatus: under_review`)
  sahibine gösterilir, başkalarına gösterilmez.
- Şifre sıfırlama: `/forgot-password` adres kayıtlı olsun olmasın aynı onay mesajını gösterir. Başarılı
  `POST /auth/password-reset/confirm` sonrası bu cihazdaki oturum `useAuth().discardSession` ile temizlenir
  ve kullanıcı `/login`'e mesajla yönlendirilir; `RESET_TOKEN_INVALID` için yeni bağlantı istenir.
- Okul e-postası doğrulama (US-07): `/profile/verify` (korumalı) adrese 24 saat geçerli link gönderir
  (`POST /users/me/student-verification`); form, bekleyen link ve doğrulanmış durumlarını gösterir.
  `/verify-student?token=…` e-postadaki linktir (backend `FRONTEND_URL` + bu yol), giriş yapmadan da açılır
  ve `POST /student-verification/confirm` ile onaylar. Süresi dolmuş, kullanılmış ya da yenisi istendiği için
  geçersiz olan link "Link invalid" gösterir. Rozet profilde ve herkese açık profilde görünür.
- Moderatör bio'yu kaldırdıysa (`bioStatus: removed`) profilde ve düzenleme ekranında bilgi notu çıkar.
- Hesap silme backend'de hazırdır (`DELETE /users/me`), web'de henüz yok; ayrı bir işte eklenecek.
- Oturum, token'ın süresi dolduğu anda (istek beklemeden) kapanır. Ayrıca herhangi bir istek `401` ya da
  `403 ACCOUNT_SUSPENDED` alırsa, istekte token olsun olmasın, kullanıcı oturum açıkken çıkış yapmış
  sayılır ve girişe yönlendirilir; oturum yokken gelen `401` (ör. giriş formunda yanlış şifre) durumu
  değiştirmez. Karar `AuthProvider`'da oturum durumuna göre verilir (`setUnauthorizedHandler`).
- Testlerde `@/test/utils`: `renderApp('/yol')` uygulamayı rotalarıyla çizer, `stubApi({ 'POST /auth/login': … })`
  sahte backend kurar, `startSignedIn()` kayıtlı oturum varmış gibi başlatır.

- İçe aktarmalarda `@/` takma adı `src/`'yi gösterir: `import { apiFetch } from '@/lib/api'`.
- Testler test ettikleri dosyanın yanında durur: `api.ts` → `api.test.ts`.
- Backend'e istekler `@/lib/api` içindeki `apiFetch` ile atılır; 2xx dışı yanıtlarda `ApiError` (status + body) fırlatır.

## İlanlar (#30)

- Rotalar: `/listings/new` (oluşturma) ve `/listings/:listingId/edit` (düzenleme) yalnızca girişliler için;
  `/listings/:listingId` (ilan detayı) herkese açık. Menüde girişliler için "Create listing" düğmesi var.
- Form (`ListingForm`) oluşturma ve düzenlemede ortaktır; doğrulama ve dönüşümler `@/lib/listing-form`'da,
  uçlar `@/lib/listings-api`'de. Sınırlar backend'deki `app/schemas/listing.py` ile aynıdır.
- Zaman her zaman İstanbul saatidir (sabit UTC+3): tarih ve saat ayrı alanlarda seçilir, `+03:00` ile
  gönderilir ve gösterim `Europe/Istanbul` ile yapılır, tarayıcının saat dilimi önemsizdir.
- Buluşma noktası Leaflet (react-leaflet) haritasına tıklanarak seçilir; harita OpenStreetMap
  karolarını kullanır ve yalnızca formu açan sayfada yüklenir (`lazy`). Tam nokta API'den yalnızca
  organizatöre ve onaylı katılımcılara döner; diğerleri ilçeyi görür (FR-13).
- Düzenlemede `PATCH` ile yalnızca değişen alanlar gider; kitle değişirse `restrictedUniversityId` de gönderilir.
  Organizatör ilanı detay sayfasından gerekçeyle iptal eder; son 24 saatteki iptalde güven puanı uyarısı gösterilir.
- Testlerde harita `vi.mock('@/components/LocationPicker', …)` ile sabit nokta seçen bir düğmeyle değiştirilir;
  ilan örnekleri `@/test/listings`'te.

## Açıklamadan ilan oluşturma (#50)

US-27, FR-41 – FR-43. Oluşturma sayfasının üstündeki "Describe your activity" kutusu (`ListingAutofill`)
bir-iki cümlelik açıklamayı `POST /listings/parse-description`'a gönderir ve dönen taslakla formu doldurur.
Hiçbir şey kendiliğinden yayımlanmaz; kullanıcı formu kontrol edip "Publish listing" ile kendisi yayımlar.
Kutu yalnızca oluşturma sayfasında var, düzenleme sayfasında yok.

- Metin 10–1000 karakter olmalı (baştaki ve sondaki boşluklar sayılmaz); sınır dışında istek gönderilmez.
- Taslak `draftToFormValues` (`@/lib/listing-form`) ile formun üzerine yazılır; boş (null) alanlara dokunulmaz.
  Kullanıcının elle yazdığı bir değer değişecekse önce onay istenir ("Replace" / "Keep my entries").
- Doldurulamayan alanlar ve yarım kalan tarih/saat formda çerçeve ve uyarıyla gösterilir
  (`draftNotes`); kullanıcı alanı değiştirince uyarı kalkar. "Saturday morning" gibi yalnızca tarihi belli
  bir açıklamada tarih yazılır, saat kullanıcıya bırakılır.
- Yer adı (`locationQuery`) koordinat değildir: buluşma noktası açıklamasına yazılır, nokta haritadan seçilir.
- Hatalar formu kilitlemez: 422 metin uzunluğu, 429 günlük 20 istek sınırı, 503 ve ağ hatası "AI is
  unavailable right now" mesajıyla gösterilir; form elle doldurulmaya devam eder.

## Katılım ve bildirimler (#44)

- İlan detayında katılımcı tarafı `JoinPanel`, organizatör tarafı `OrganizerPanel`'dir; uçlar `@/lib/participation-api`.
  İstek mesajı isteğe bağlıdır (en fazla 300 karakter); sonuç ilanın katılım moduna göre `pending`, `approved`
  ya da (doluysa) `waitlisted` olur. Her işlemden sonra ilan yeniden istenir: onaylanan kullanıcı tam buluşma
  noktasını ancak yeni yanıtla görür (FR-13). Bekleme listesi sırası ve teklif süresi ilan yanıtında olmadığı
  için `GET /users/me/join-requests`'ten bulunur.
- İlan detayı oturum durumu ve kullanıcıya bağlıdır: oturum kapanınca (süre dolması, askıya alma) ya da hesap
  değişince yeniden yüklenir; işlem sürerken oturum değişirse sonucu yok sayılır.
- `/my-requests` (isteklerim; yaklaşan / tümü, sayfalı) ve `/notifications` (bildirimler; okunmamış filtresi,
  tekil ve toplu okundu işaretleme, 20'şer sayfa) yalnızca girişliler içindir.
- Bildirimler sayfasında gruplar (#165): All, Requests, Activities, Messages, Ratings, Account & moderation.
  Filtre sunucuda (`GET /notifications?group=`), sekme adreste (`?group=`) tutulur, sekme değişince 1. sayfaya
  dönülür. Rozetler yanıttaki `unreadByGroup`'tan gelir. "Mark all as read" tüm grupları okundu yapar.
- Navbar okunmamış bildirim sayısını `useUnreadCount` ile gösterir; bir sayfa okundu işaretleyince
  `notifyNotificationsChanged()` çağırır, sayı yenilenir.
- Testlerde katılım örnekleri `@/test/listings`'te (`joinRequest`, `viewerWith`). `stubApi` anahtarı sorgu
  dizgisiyle tam eşleşmezse yolun kendisine bakar (`'GET /notifications'`).

## Yoklama, puanlama ve engelleme (#47)

- Etkinlik bittikten sonra (`status: completed`) ilan detayında `AfterActivityPanel` görünür; yalnızca
  organizatör ve onaylı katılımcılar görür. Uçlar `@/lib/ratings-api`'de (backend #49).
- **Yoklama** (US-39, yalnızca organizatör): bitişten sonraki 24 saat içinde katılımcılar "Attended" /
  "No-show" işaretlenir; yalnızca değişenler `PUT /listings/{id}/attendance` ile gider. İşaretlenmeyenler
  gelmiş sayılır. Süre dolunca liste salt okunur olur.
- **Puanlama** (US-24): yoklama kesinleşince (bitiş + 24 sa) diğer katılımcılar 1-5 yıldızla bir kez
  puanlanır; pencere bitiş + 72 saatte kapanır. Tek tek puanlar kimseye gösterilmez.
- **No-show itirazı** (US-45): `ratings/mine` 403 `NOT_AN_ATTENDEE` dönerse katılımcı no-show
  işaretlenmiştir ve itiraz formu doğrudan açılır. Yoklama kesinleşmeden de "Marked as a no-show by
  mistake?" ile itiraz edilebilir (10–500 karakter, bir kez).
- **Engelleme** (US-40): herkese açık profilde onaylı "Block" / "Unblock"; kendi profilinde "Blocked users"
  ile engellenenler listelenir ve engel kaldırılır. Liste yalnızca istenince yüklenir.

## Etkinliklerim (#166)

- `/my-activities` (yalnızca girişliler): düzenlediğim ve katıldığım etkinlikler tek sayfada, **Upcoming**
  (under_review, open, full, started; en yakın önce) ve **Past** (completed, cancelled; en yeni önce). Taslaklar
  gösterilmez. Mobildeki "My Activities" sekmesi referanstır.
- Veri `@/lib/my-activities`'te: `GET /listings?organizer=me` ve
  `GET /users/me/join-requests?upcomingOnly=false&status=pending,approved,waitlisted,offered`, iki ucun da tüm
  sayfaları (100'er) çekilir. Bölüm ilanın durumuna göre seçilir; `upcomingOnly=true` başlamış etkinlikleri
  dışarıda bıraktığı için kullanılmaz. Aynı ilan bir kez gösterilir, organizatörlük önce gelir.
- İlan iptal edilince istek kendi durumunda kalır; "Cancelled" etiketi ilan durumundan gelir. Mobil iptal
  edilenleri göstermez, web gösterir (issue #166). Bekleyen istek ilanın başlangıç saati geçince `expired` sayılır
  ve listeden düşer.
- All / Joined / Organized filtresi istemcide uygulanır ve adreste (`?filter=`) tutulur.
- Menüde yalnızca "My activities" var (PO kararı): "My listings" (`/my-listings`) ve "My requests"
  (`/my-requests`) menüden kalktı, rotaları duruyor ve bu sayfanın üstünden bağlanıyor. Teklif yanıtlama, istek
  geri çekme ve etkinlikten ayrılma `/my-requests`'te.
