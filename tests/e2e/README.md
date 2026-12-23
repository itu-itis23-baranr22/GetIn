# Uçtan uca testler (WBS-3.3, #54)

#54'ün tanımı: canlı sisteme karşı web ve mobilde uçtan uca senaryolar, ardından hata düzeltme.
Bitiş koşulu: kritik senaryoların hepsi geçiyor ve engelleyici hata kalmıyor.

Bu klasörde dört parça var:

| Parça | Ne yapar | Nerede |
|---|---|---|
| Smoke | Her deploy'dan sonra birkaç saniyede: API, veritabanı, web ve CORS ayakta mı | [`../smoke/`](../smoke/README.md) |
| API senaryoları | Requirements Spec'teki kabul senaryolarını (US-xx-Sy) canlı API'ye gerçek HTTP istekleriyle dener | [`api/scenarios.py`](api/scenarios.py) |
| Web senaryoları | Playwright ile gerçek tarayıcıda; masaüstü ve telefon ekranında | [`web/`](web/) |
| Claude in Chrome kontrolü | Tek hesapla kısa görsel gezinti: bozuk görünüm, anlaşılmayan metin, konsol hataları; Claude in Chrome'a yapıştırılan istemler | [`chrome/`](chrome/README.md) |

Kaynak: Requirements Analysis PR'ındaki (#87) `tests/features/*.feature` dosyaları. Oradaki
senaryoların tamamı backend testlerinde tek tek var (`tests/backend/**/test_usXX_*`). Buradaki
senaryolar, aynı davranışların deploy edilmiş sistemde uçtan uca çalıştığını gösterir.

## Çalıştırma

### Canlı sisteme karşı

```bash
# Hesap gerekmeyen kontroller (canlıya bir şey yazmaz)
python tests/smoke/smoke.py
python tests/e2e/api/scenarios.py
cd tests/e2e/web && npm ci && npx playwright install chromium && npx playwright test

# Test hesaplarıyla (bkz. "Test hesapları")
export SMOKE_EMAIL=... SMOKE_PASSWORD=... SMOKE_EMAIL_2=... SMOKE_PASSWORD_2=... \
       SMOKE_EMAIL_3=... SMOKE_PASSWORD_3=...
python tests/e2e/api/scenarios.py            # tümü
python tests/e2e/api/scenarios.py --only A   # tek yolculuk
python tests/e2e/api/scenarios.py --only US-04
```

Playwright raporu: `npx playwright show-report` (hata olan testlerde ekran görüntüsü ve trace).
Adım adım izlemek için `npx playwright test --ui` ya da `--headed`.

Yoklama testi (R-01) etkinliğin bitmesini beklediği için ~20 dakika sürer ve varsayılan
çalıştırmada atlanır:

```bash
E2E_SLOW=1 npx playwright test specs/attendance.spec.ts --project=desktop
```

Etkinlik bitince ilanı arka plan görevi tamamlar. Canlıda görev açık; yerel yığında
`local_stack.py --background-jobs` ile başlatılmalı.

### Yerelde, develop'a karşı

Canlı sistem `main`'den deploy edilir ve develop'un gerisinde kalabilir. Canlı API yalnızca
Vercel adresine CORS izni verir, Vercel önizlemeleri de girişle korunur. Bu yüzden henüz
yayınlanmamış özellikler yerel bir yığına karşı denenir. Test hesapları yerel veritabanında
açılır, canlıya hiçbir şey yazılmaz:

```bash
# 1. Backend: geçici SQLite, kategoriler, İTÜ, 3 test hesabı (SMOKE_... satırlarını yazar)
python tests/e2e/local_stack.py --accounts 3 --port 8765

# 2. Web: develop'u bu backend'e bağlı build edip sun
cd web && VITE_API_URL=http://127.0.0.1:8765 npx vite build --outDir ../.e2e-dist \
  && npx vite preview --outDir ../.e2e-dist --port 4173 --host localhost

# 3. Testler (1. adımın yazdığı SMOKE_... değişkenleriyle)
python tests/smoke/smoke.py --api http://127.0.0.1:8765 --no-web
python tests/e2e/api/scenarios.py --api http://127.0.0.1:8765
cd tests/e2e/web && E2E_WEB_URL=http://localhost:4173 E2E_API_URL=http://127.0.0.1:8765 \
  npx playwright test
```

`local_stack.py` gerçek e-posta ve AI servisine istek göndermez (yereldeki `.env` anahtarları
boşaltılır).

### Kendi testleri

`tests/backend/e2e/` ve `tests/backend/smoke/`, API senaryolarını ve smoke betiğini uygulamanın
kendisine karşı çalıştırır. Bir API değişikliği senaryoları bozarsa normal backend testlerinde
görülür.

### GitHub Actions

`.github/workflows/e2e-live.yml`, Actions sekmesinden **E2E (canlı)** > **Run workflow** ile elle
başlatılır. Smoke, API senaryoları ve Playwright ayrı job'lardır. Playwright raporu artifact olarak
yüklenir. Hesap bilgileri repo secret'larından okunur: `SMOKE_EMAIL`, `SMOKE_PASSWORD`,
`SMOKE_EMAIL_2`, `SMOKE_PASSWORD_2`, `SMOKE_EMAIL_3`, `SMOKE_PASSWORD_3`. Workflow ancak
varsayılan branch'e merge edildikten sonra Actions sekmesinde görünür.

## Test hesapları

Canlıda yazan senaryolar için üç hesap gerekir: organizatör, katılımcı ve ikinci katılımcı.
Bunlar bir kez açılır; betikler hesap açmaz. `example.com` gibi e-posta almayan bir alan adı
kullanılabilir (kayıt e-posta göndermez). Şifre sıfırlama gerekirse ekibin erişebildiği adresler
seçilmeli. Bu hesaplarla gerçek ilan açılmamalı.

Kurallar:

- **Günde 5 ilan:** Kullanıcı başına günde en fazla 5 ilan açılabilir. Bu yüzden API senaryoları
  iki ilan üzerinde ilerleyen iki yolculuktur:
  - A: onaylı katılım
  - B: açık ilan ve bekleme listesi

  Tam bir API çalıştırması organizatörden 2 ilan harcar, smoke 1, web akışları 2 (R-01 ile 3).
  Smoke + API + web birlikte günde bir kez çalıştırılabilir (5 ilan). Sınır dolarsa ilgili adımlar
  başarısız değil, atlandı sayılır.
- **Temizlik:**
  - Açılan ilanlar sonunda iptal edilir. İptal edilenler aramada çıkmaz ama veritabanında kalır;
    başlıklarındaki `[smoke]` ön ekinden tanınır.
  - Değiştirilen profil ve bildirim tercihleri eski hâline döndürülür.
- **Başarısız giriş sayacı:** Yanlış şifre denemeleri var olmayan adreslerle yapılır; test
  hesabının sayacı (US-02-S5) artmaz.

## Senaryo kataloğu ve sonuçlar

Sonuçlar 4 Aralık 2026 tarihli çalıştırmadan. "Yerel": develop (`0c30300`) yerel yığına
karşı. "Canlı": `main` (#94, 30 Kasım sürümü). "Hesap bekliyor": canlıda test hesabı henüz yok.

### API (42 senaryo)

`A:` ve `B:` ile başlayanlar yolculuk adımlarıdır; bir adım düşerse aynı yolculuğun sonrakiler
atlanır.

| No | Kabul senaryosu | Ne deneniyor | Hesap | Yerel | Canlı |
|---|---|---|---|---|---|
| A-01 | US-01-S2 | Aynı e-posta farklı harflerle tekrar kaydedilemiyor | 1 | geçti | hesap bekliyor |
| A-02 | US-01-S3 | Kısa şifreyle kayıt reddediliyor | 0 | geçti | geçti |
| A-03 | US-01-S4 | 18 yaş beyanı olmadan kayıt reddediliyor | 0 | geçti | geçti |
| A-04 | US-02-S2 | Yanlış bilgilerle giriş 401 alıyor | 0 | geçti | geçti |
| A-05 | US-02-S1, US-02-S4 | Giriş çalışıyor, e-postanın harf büyüklüğü önemsiz | 1 | geçti | hesap bekliyor |
| A-06 | US-02-S6 | Çıkış yapınca token sunucuda geçersiz oluyor | 1 | geçti | hesap bekliyor |
| A-07 | US-03-S3 | Oturumsuz istekler 401 alıyor | 0 | geçti | geçti |
| A-08 | US-03-S2 | Moderatör olmayan kullanıcı moderasyon kuyruğunu göremiyor | 1 | geçti | hesap bekliyor |
| A-09 | US-04-S1, US-04-S2 | Profil ve ilgi alanları güncelleniyor | 1 | geçti | hesap bekliyor |
| A-10 | US-04-S3 | Geçersiz deneyim seviyesi reddediliyor | 1 | geçti | hesap bekliyor |
| A-11 | US-05-S1 | Herkese açık profilde e-posta yok | 2 | geçti | hesap bekliyor |
| A-12 | US-09-S2 | Geçmiş tarihli ilan reddediliyor | 1 | geçti | hesap bekliyor |
| A-13 | US-09-S3 | Geçersiz kapasite reddediliyor | 1 | geçti | hesap bekliyor |
| A-14 | US-09-S4 | Zorunlu alanı eksik ilan reddediliyor | 1 | geçti | hesap bekliyor |
| A-15 | US-09-S1, US-28-S2 | A: Geçerli ilan yayımlanıyor ve görünür | 1 | geçti | hesap bekliyor |
| A-16 | US-16-S1 | A: Yeni ilan varsayılan listede çıkıyor | 1 | geçti | hesap bekliyor |
| A-17 | US-16-S2 | A: Birleşik filtreler doğru sonuç veriyor | 1 | geçti | hesap bekliyor |
| A-18 | US-16-S3 | A: Mesafe filtresi çalışıyor | 1 | geçti | hesap bekliyor |
| A-19 | US-35-S1, US-35-S2 | A: Anahtar kelime tek başına ve filtreyle | 1 | geçti | hesap bekliyor |
| A-20 | US-18-S3 | A: Kendi ilanına istek gönderilemiyor | 1 | geçti | hesap bekliyor |
| A-21 | US-03-S1 | A: Başkasının ilanı düzenlenemiyor | 2 | geçti | hesap bekliyor |
| A-22 | US-18-S1, US-12-S1 | A: İstek organizatöre bildiriliyor, onaydan önce tam konum gizli | 2 | geçti | hesap bekliyor |
| A-23 | US-18-S2 | A: Aynı ilana ikinci istek gönderilemiyor | 2 | geçti | hesap bekliyor |
| A-24 | US-19-S1, US-12-S2 | A: Onay katılımcıya bildiriliyor, tam konum görünüyor | 2 | geçti | hesap bekliyor |
| A-25 | US-10-S1 | A: Saat değişince katılımcıya bildirim gidiyor | 2 | geçti | hesap bekliyor |
| A-26 | US-23-S1, US-37-S1 | A: Onaylı katılımcı panoya yazıp mesajını silebiliyor | 2 | geçti | hesap bekliyor |
| A-27 | US-23-S2 | A: Onaylanmamış kullanıcı panoya yazamıyor | 3 | geçti | hesap bekliyor |
| A-28 | US-19-S2, US-18-S6 | A: Reddedilen kullanıcı bildirim alıyor ve tekrar istek atamıyor | 3 | geçti | hesap bekliyor |
| A-29 | US-11-S1 | A: İptal edilen ilan katılımcıya bildiriliyor | 2 | geçti | hesap bekliyor |
| A-30 | US-36-S2 | B: Açık ilana katılım hemen onaylanıyor | 2 | geçti | hesap bekliyor |
| A-31 | US-36-S3, US-20-S1 | B: Dolu ilana katılan bekleme listesine giriyor | 3 | geçti | hesap bekliyor |
| A-32 | US-21-S1, US-12-S5 | B: Ayrılan katılımcı organizatöre bildiriliyor, tam konum yeniden gizli | 2 | geçti | hesap bekliyor |
| A-33 | US-20-S2 | B: Boşalan yer bekleme listesine teklif ediliyor ve kabul ediliyor | 3 | geçti | hesap bekliyor |
| A-34 | US-37-S2, US-37-S3 | B: Organizatör mesaj silebiliyor, başkası silemiyor | 3 | geçti | hesap bekliyor |
| A-35 | US-19-S5 | B: Organizatör katılımcıyı çıkarıyor, yer sıradakine teklif ediliyor | 3 | geçti | hesap bekliyor |
| A-36 | US-20-S4 | B: Teklif cezasız reddedilebiliyor | 3 | geçti | hesap bekliyor |
| A-37 | US-38 | Push tercihi kapatılıp açılabiliyor | 1 | geçti | hesap bekliyor |
| A-38 | US-22 | Push token kaydediliyor ve siliniyor | 1 | geçti | hesap bekliyor |
| A-39 | FR-27 | Bildirimler okundu işaretlenebiliyor | 1 | geçti | hesap bekliyor |
| A-40 | US-13-S3 | Doğrulanmamış kullanıcı kulüp açamıyor | 1 | geçti | hesap bekliyor |
| A-41 | US-26-S2 | Öneriler yanıt veriyor | 1 | geçti | hesap bekliyor |
| A-42 | US-27-S1, US-27-S4 | Açıklamadan ilan formu dolduruluyor | 1 | geçti | hesap bekliyor |

### Web (14 senaryo × masaüstü ve telefon ekranı)

| No | Kabul senaryosu | Ne deneniyor | Hesap | Yerel | Canlı |
|---|---|---|---|---|---|
| W-01 | – | Ana sayfadan kayıt ve giriş sayfalarına gidiliyor | 0 | geçti | geçti |
| W-02 | US-03-S3 | Oturumsuz kullanıcı korumalı sayfadan girişe yönleniyor | 0 | geçti | **düştü** (1) |
| W-03 | US-01-S3, US-01-S4 | Kayıt formu eksik bilgiyi sunucuya göndermeden reddediyor | 0 | geçti | geçti |
| W-04 | US-02-S2 | Yanlış bilgilerle giriş hata gösteriyor | 0 | geçti | geçti |
| W-05 | US-32 | Şifre sıfırlama isteği adres var mı belli etmiyor | 0 | geçti | **düştü** (1) |
| W-06 | US-32 | Geçersiz şifre sıfırlama linki anlaşılır hata veriyor | 0 | geçti | **düştü** (1) |
| W-07 | – | Gizlilik bildirimi ve bilinmeyen sayfa | 0 | geçti | **düştü** (1) |
| W-08 | – | Tema değişiyor ve yenilemede korunuyor | 0 | geçti | geçti |
| W-09 | – | Derin bağlantı sayfa yenilenince açılıyor | 0 | geçti | geçti |
| W-10 | US-02-S1, US-02-S6 | Giriş, korumalı sayfaya geri dönüş, profil, çıkış | 1 | geçti | hesap bekliyor |
| W-11 | US-02-S4 | E-posta büyük harfle yazılsa da giriş yapılıyor | 1 | geçti | hesap bekliyor |
| W-12 | US-04-S2 | Profil düzenleniyor (sonra eski hâline dönüyor) | 1 | geçti | hesap bekliyor |
| W-13 | US-05-S1 | Başkasının herkese açık profili e-posta göstermiyor | 2 | geçti | hesap bekliyor |
| W-14 | – | Bilinmeyen kullanıcının profili anlaşılır mesaj veriyor | 1 | geçti | hesap bekliyor |

(1) Canlı web develop'un gerisinde; bkz. Bulgu 1.

### Web, çok hesaplı akışlar (12 senaryo, yalnızca masaüstü)

[`web/specs/flows.spec.ts`](web/specs/flows.spec.ts). Üç hesabın her biri kendi tarayıcı
oturumunda açık kalır, böylece hesaplar arasında çıkış yapmadan geçilir. Testler sırayla birbirinin
bıraktığı durumdan devam eder. Organizatörden 2 ilan harcar (R-01 ile 3). İlanlar sonda iptal
edilir, engeller kaldırılır. Telefon projesinde çalışmaz, yoksa aynı ilanlar iki kez açılırdı.

| No | Kabul senaryosu | Ne deneniyor | Hesap | Yerel |
|---|---|---|---|---|
| F-01 | US-09-S2…S4 | Geçmiş tarih, kapasite 1, süre 10 dk: form yayımlamıyor, alan işaretleniyor | 1 | geçti |
| F-02 | US-09-S1, US-12-S1 | Haritadan nokta seçilerek onaylı ilan açılıyor; ziyaretçi tam konumu görmüyor | 1 | geçti |
| F-03 | US-18-S1, US-18-S3, US-19-S1, US-12-S2 | İstek, "My requests", organizatör onayı, onaydan sonra tam konum | 2 | geçti |
| F-04 | US-19-S2, US-18-S6 | Reddedilen kullanıcı tekrar istek gönderemiyor, konumu görmüyor | 3 | geçti |
| F-05 | US-10-S1 | Organizatör saati değiştiriyor | 1 | geçti |
| F-06 | US-23, US-37 | Pano: onaylı katılımcı yazıp siliyor, reddedilen göremiyor, organizatör başkasının mesajını siliyor | 3 | geçti |
| F-07 | US-36-S2, US-36-S3, US-20-S1, US-20-S2, US-21-S1, US-19-S5 | Açık ilan: hemen katılım, dolunca bekleme listesi, ayrılınca yer teklifi ve kabul, organizatör çıkarıyor | 3 | geçti |
| F-08 | FR-27, NFR-10.2 | Sekiz olayın İngilizce bildirimi doğru kişiye gidiyor; okundu, tümü okundu, bildirimden ilana | 3 | geçti |
| F-09 | US-39 | Herkese açık profilden engelleme, "Blocked users" listesinden kaldırma | 3 | geçti |
| F-10 | US-06 | Yeni açılan geçici hesap panoya yazıp siliniyor; mesaj "Deleted user" olarak kalıyor, giriş yapılamıyor | 1 + geçici | geçti |
| F-11 | US-11-S1 | Organizatör ilanı iptal ediyor, katılımcıya bildiriliyor | 2 | geçti |
| R-01 | US-24, US-45 | `E2E_SLOW=1`: etkinlik bitince yoklama alınıyor; no-show işaretlenen itiraz formunu görüyor (göndermiyor) | 3 | kısmen (2) |

Sonuçlar 23 Aralık 2026, develop (`test/54-claude-in-chrome`) yerel yığına karşı. Canlıda henüz
çalıştırılmadı.

(2) Yoklamanın açılması ve kaydedilmesi geçti. Test, yanlış bir kontrolden (işaretlenmeyen
katılımcının "Attended" düğmesi basılı sanılmıştı) sonra düştü; o kontrol kaldırıldı. Son adım
(no-show işaretlenenin itiraz formunu görmesi) henüz bir çalıştırmada doğrulanmadı.

Puanlama burada yok: yoklama kesinleştikten sonra, etkinlik bittikten 24 saat sonra açılıyor
(`tests/backend/ratings`). No-show itirazı ve şikâyet canlıda moderasyon kuyruğuna düşeceği için
gönderilmiyor.

### Mobil (elle, bloklu)

Mobil uygulamada şu an yalnızca yer tutucu ekranlar var. Giriş (#27) ve diğer ekranlar
geldiğinde Android development build'inde (EAS) şu kontrol listesi elle denenmeli; geçen
satırlara tarih ve deneyenin adı yazılmalı:

| No | Kabul senaryosu | Adımlar | Sonuç |
|---|---|---|---|
| M-01 | US-01-S1, US-02-S1 | Kayıt ol, çıkış yap, tekrar giriş yap | bloklu (#27) |
| M-02 | US-16-S1, US-17-S1 | Keşfet listesi ve harita konum izniyle açılıyor; izin reddedilince liste yine çalışıyor (US-17-S2) | bloklu |
| M-03 | US-09-S1 | Haritadan nokta seçerek ilan aç | bloklu |
| M-04 | US-18-S1, US-19-S1 | İkinci telefondan katılma isteği gönder, ilk telefondan onayla | bloklu |
| M-05 | US-22, #42 | Onaydan sonra push bildirimi geliyor; dokununca bildirimler ekranı açılıyor | bloklu (#42, #86) |
| M-06 | US-23-S1 | Onaylı katılımcı panoya yazıyor, organizatör görüyor | bloklu |
| M-07 | US-24-S1 | Etkinlik bitince yoklama ve puanlama | bloklu (#47) |
| M-08 | – | Uygulama arka plana alınıp açılınca oturum korunuyor | bloklu |

### Uçtan uca denenmeyenler

Aşağıdakiler canlıda bir çalıştırma içinde denenemez: zaman geçmesi gerekiyor, ya da canlıda
gerçek kullanıcıları etkiler. Hepsi backend testlerinde senaryo senaryo var; demo öncesi elle
denenmeli.

| Kabul senaryoları | Neden burada yok | Nerede kapsanıyor |
|---|---|---|
| US-02-S3, US-02-S5 | Oturum süresi dolması, hesap kilitleme: test hesabını kilitler | `tests/backend/auth` |
| US-07, US-08, US-41 | Öğrenci doğrulama gerçek okul e-postası ister | `tests/backend/verification` |
| US-13, US-14, US-15, US-33, US-34 (US-13-S3 hariç) | Kulüp için doğrulanmış öğrenci ve moderatör gerekir | `tests/backend/clubs` |
| US-18-S4, US-18-S5 | Eşzamanlı istekler; PostgreSQL testleri | `tests/backend/participation` |
| US-18-S7, US-20-S3, US-20-S5, FR-29 | Süre dolması ve hatırlatmalar zamanı bekler | `tests/backend/participation`, `notifications` |
| US-24, US-25, US-39, US-40, US-42 | Etkinliğin bitmesi gerekir; engelleme canlıda yok (#104) | `tests/backend/ratings` |
| US-28-S1, US-28-S3…S9, US-29, US-30, US-31 | Uygunsuz içerik ve şikâyet canlı moderasyon kuyruğuna düşer | `tests/backend/moderation`, `moderation_panel` |
| US-26-S1, US-26-S3 | Gerçek öneri için embedding ve geçmiş gerekir | `tests/backend/recommendations*` |
| US-27-S2, US-27-S3, US-27-S5, US-27-S6 | Gemini çağrısı; günlük sınır ve maliyet | `tests/backend/listing_ai` |
| US-32 (e-posta) | Şifre sıfırlama e-postasının gelmesi | elle; `tests/backend/auth` |

## Bulgular (4 Aralık 2026)

Engelleyici hata bulunmadı. 42 API senaryosu ve 14 web senaryosu develop'a karşı geçiyor. Canlıyla
ilgili bulgular:

1. **Canlı sürüm develop'un 17 commit gerisinde.** Canlı web ve API, 30 Kasım'daki #94 sürümünden
   (`main`). Sonra merge edilenler canlıda yok:
   - #95 kulüp API'si: `GET /clubs` ve üyelik uç noktaları canlıda yok.
   - #96 Brevo e-posta.
   - #100 web profil düzenleme, şifre sıfırlama ve gizlilik sayfaları. Canlıda
     `/forgot-password` "Coming soon" gösteriyor, `/privacy` ve `/profile/edit` "Page not found"
     veriyor (W-02, W-05, W-06, W-07).

   Canlıdaki kayıt formunda "I have read and accept the privacy notice" kutusu var, ama bildirimin
   kendisi canlıda okunamıyor. Kullanıcı görmediği bir metni kabul ediyor. Bir `develop` → `main`
   sürüm PR'ı ile çözülür.
2. **Vercel önizlemeleri test edilemiyor.** Önizleme adresleri Vercel girişiyle korunuyor ve canlı
   API'nin CORS listesinde değil. Sürümden önce develop'u denemenin tek yolu yerel yığın
   (`local_stack.py`). Önizlemelerde test istenirse Vercel Deployment Protection ve
   `CORS_ORIGINS` ayarlanmalı.
3. **Mesafe filtresi ilçe merkezine ölçülüyor (FR-13.2).** Kampüsten "5 km içinde" aranınca
   kampüsteki etkinlik çıkmıyor, çünkü Sarıyer'in merkezi ~7 km uzakta. Gizlilik için bilinçli
   bir tasarım. Ama kullanıcıyı şaşırtabilir; arayüzde "mesafe ilçe merkezine göre" notu
   gösterilmesi PO'ya sorulmalı.
4. **Günlük 5 ilan sınırı test hesaplarını da kapsıyor.** Canlıda günde en fazla iki tam API
   çalıştırması yapılabilir. Daha sık gerekirse test hesapları için sınırın kaldırılması
   değerlendirilebilir.
5. **Mobil uçtan uca test yapılamıyor.** Uygulamada yalnızca yer tutucu ekranlar var (#27). #54'ün
   bitiş koşulu mobil senaryoları da kapsadığı için bu, Sprint 4'ün en büyük riski.
