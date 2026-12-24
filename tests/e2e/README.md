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
başlatılır. Smoke, API senaryoları ve Playwright ayrı job'lardır ve sırayla çalışır: API ile web aynı
hesaplarla engelleme yapar (A-43, W-18). Ayrı çalıştırmalar da birbirini bekler. Playwright raporu artifact
olarak yüklenir. Job özetinde atlanan senaryolar geçenlerden ayrı sayılır ve nedenleriyle listelenir;
atlanan bir senaryo kabul edilmiş sayılmaz.

Hesap bilgileri repo secret'larından okunur: `SMOKE_EMAIL`, `SMOKE_PASSWORD`,
`SMOKE_EMAIL_2`, `SMOKE_PASSWORD_2`, `SMOKE_EMAIL_3`, `SMOKE_PASSWORD_3`. Workflow ancak
varsayılan branch'e merge edildikten sonra Actions sekmesinde görünür.

## Test hesapları

Canlıda yazan senaryolar için üç hesap gerekir: organizatör, katılımcı ve ikinci katılımcı.
Bunlar bir kez açılır; betikler hesap açmaz. `example.com` gibi e-posta almayan bir alan adı
kullanılabilir (kayıt e-posta göndermez). Şifre sıfırlama gerekirse ekibin erişebildiği adresler
seçilmeli. Bu hesaplarla gerçek ilan açılmamalı.

Organizatör hesabı (`SMOKE_EMAIL`) moderatör ya da doğrulanmış öğrenci **olmamalı**: W-17 erişim
engellerini bu hesapla dener ve ön koşul sağlanmazsa düşer.

Kurallar:

- **Günde 5 ilan:** Kullanıcı başına günde en fazla 5 ilan açılabilir. Bu yüzden API senaryoları
  iki ilan üzerinde ilerleyen iki yolculuktur:
  - A: onaylı katılım
  - B: açık ilan ve bekleme listesi

  Tam bir çalıştırma birinci hesaptan (organizatör) smoke için 1, API için 2, W-19 (masaüstü +
  telefon) için 2 olmak üzere tam 5 ilan harcar. Çok hesaplı web akışları ilanlarını üçüncü
  hesapla açar: 2 ilan (R-01 ile 3). Sınır dolarsa (`DAILY_LIMIT_REACHED`) ilgili adımlar
  başarısız değil, atlandı sayılır. W-19'da başka bir 429 yanıtı hatadır.
- **Temizlik:**
  - Açılan ilanlar sonunda iptal edilir. İptal edilenler aramada çıkmaz ama veritabanında kalır;
    başlıklarındaki `[smoke]` ön ekinden tanınır.
  - Değiştirilen profil ve bildirim tercihleri eski hâline döndürülür.
  - Web testlerinde temizlik isteği (giriş, ilan iptali, engel kaldırma) başarısız olursa test düşer.
- **Başarısız giriş sayacı:** Yanlış şifre denemeleri var olmayan adreslerle yapılır; test
  hesabının sayacı (US-02-S5) artmaz.

## Senaryo kataloğu ve sonuçlar

Sonuçlar **22 Aralık 2026** tarihli yerel çalıştırmadan (`feature/54-e2e-sprint4`, `develop`
`391ab78` ile birleştirilmiş hâli). "Canlı" sütunu 4 Aralık çalıştırmasından kalmadır; `#136` ile
`develop` → `main` sürümü çıktıktan sonra repo secret'larına test hesapları eklendiğinde `E2E (canlı)` workflow'u
yeniden çalıştırılıp güncellenmelidir.

### API (44 senaryo)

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
| A-43 | US-40 | Kullanıcı engellenebiliyor ve engel kaldırılabiliyor | 2 | geçti | hesap bekliyor |
| A-44 | FR-17 | Onaylanmış kulüpler listeleniyor ve aranabiliyor | 0 | geçti | bekleniyor |

### Web (19 senaryo × masaüstü ve telefon ekranı = 38 test)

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
| W-15 | US-16-S1, US-17-S2, US-35-S1 | Keşif filtreleri ve konumsuz haritada nokta seçimi | 0 | geçti | bekleniyor |
| W-16 | FR-17 | Kulüpler dizini araması ve olmayan ilan 404 ekranı | 0 | geçti | bekleniyor |
| W-17 | US-03-S2, US-13-S3 | Moderatör olmayan kullanıcıya erişim engeli ve doğrulanmamış kulüp başvurusu uyarısı | 1 | geçti | hesap bekliyor |
| W-18 | US-40 | Herkese açık profilden kullanıcı engelleme ve profildeki listeden engeli kaldırma | 2 | geçti | hesap bekliyor |
| W-19 | US-09..12, US-16, US-18..19, US-22..23, US-29, US-35, US-37 | İki kullanıcıyla tam ilan yaşam döngüsü (haritada nokta seçerek ilan açma, keşif araması, gizli konum, katılma isteği, isteklerim, pano erişim engeli, bildirimden onay, tam konumun açılması, mesaj panosu yazma/silme, düzenleme, iptal ve bildirim okundu). **US-29 kısmi:** yalnızca ilan ve mesajdaki şikayet düğmesinin göründüğü doğrulanır, şikayet gönderilmez | 2 | geçti | hesap bekliyor |

(1) 4 Aralık'taki eski canlı sürümden; `#136` release'i ile `develop` `main`'e alındı.

### Web, çok hesaplı akışlar (12 senaryo, yalnızca masaüstü)

[`web/specs/flows.spec.ts`](web/specs/flows.spec.ts). Üç hesabın her biri kendi tarayıcı
oturumunda açık kalır, böylece hesaplar arasında çıkış yapmadan geçilir. Testler sırayla birbirinin
bıraktığı durumdan devam eder. Organizatör üçüncü hesaptır (`SMOKE_EMAIL_3`) ve 2 ilan harcar
(R-01 ile 3); birinci hesabın günlük sınırı smoke, API ve W-19'a kalır. İlanlar sonda iptal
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
| R-01 | US-24, US-45 | `E2E_SLOW=1`: etkinlik bitince yoklama alınıyor; no-show işaretlenen itiraz formunu açıyor (göndermiyor) | 3 | geçti (2) |

Sonuçlar 24 Aralık 2026, develop ile birleştirilmiş `test/54-claude-in-chrome` yerel yığına karşı;
smoke, API senaryoları ve bütün web testleri aynı gün sırayla çalıştı, hiçbiri ilan sınırı yüzünden
atlanmadı. Canlıda henüz çalıştırılmadı.

(2) Yoklama etkinlik bittikten 24 saat sonra kesinleşir. O zamana kadar no-show işaretlenen
kullanıcı puanlama bölümünde yalnızca "Marked as a no-show by mistake?" düğmesini görür (ayrıca
`marked_no_show` bildirimi alır); itiraz formu bu düğmeyle açılır ve bu sürede de gönderilebilir
(FR-57.2). Test bu hâli dener; kesinleşmeden sonraki açık form `tests/backend/ratings`'te.

Puanlama burada yok: yoklama kesinleştikten sonra, etkinlik bittikten 24 saat sonra açılıyor
(`tests/backend/ratings`). No-show itirazı ve şikâyet canlıda moderasyon kuyruğuna düşeceği için
gönderilmiyor.

### Mobil (elle, EAS Android build bekliyor)

Mobil ekranların tamamı 12 Aralık'ta `develop`'a merge edildi (`#125`–`#133`, gözden geçirme
düzeltmeleri `#138`'de). Android development build'i (`#37`, EAS) alındığında şu kontrol listesi
gerçek cihazda elle denenmeli; geçen satırlara tarih ve deneyenin adı yazılmalı:

| No | Kabul senaryosu | Adımlar | Sonuç |
|---|---|---|---|
| M-01 | US-01-S1, US-02-S1 | Kayıt ol, çıkış yap, tekrar giriş yap | build bekliyor (#37) |
| M-02 | US-16-S1, US-17-S1 | Keşfet listesi ve harita konum izniyle açılıyor; izin reddedilince liste yine çalışıyor (US-17-S2) | build bekliyor (#37) |
| M-03 | US-09-S1 | Haritadan nokta seçerek ilan aç | build bekliyor (#37) |
| M-04 | US-18-S1, US-19-S1 | İkinci telefondan katılma isteği gönder, ilk telefondan onayla | build bekliyor (#37) |
| M-05 | US-22, #42 | Onaydan sonra push bildirimi geliyor; dokununca bildirimler ekranı açılıyor | build bekliyor (#37, #42) |
| M-06 | US-23-S1 | Onaylı katılımcı panoya yazıyor, organizatör görüyor | build bekliyor (#37) |
| M-07 | US-24-S1 | Etkinlik bitince yoklama ve puanlama | build bekliyor (#37) |
| M-08 | – | Uygulama arka plana alınıp açılınca oturum korunuyor | build bekliyor (#37) |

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
| US-24, US-25, US-39, US-42 | Etkinliğin bitmesi gerekir (`US-40` engelleme A-43 ve W-18'de deneniyor) | `tests/backend/ratings` |
| US-28-S1, US-28-S3…S9, US-29, US-30, US-31 | Uygunsuz içerik ve şikâyet canlı moderasyon kuyruğuna düşer. W-19 şikâyet düğmelerinin göründüğünü doğrular; gönderim (US-29-S1) ve tekrar şikâyet (US-29-S2) burada denenmez | `tests/backend/moderation`, `moderation_panel`; web formu `ReportDialog.test.tsx` |
| US-26-S1, US-26-S3 | Gerçek öneri için embedding ve geçmiş gerekir | `tests/backend/recommendations*` |
| US-27-S2, US-27-S3, US-27-S5, US-27-S6 | Gemini çağrısı; günlük sınır ve maliyet | `tests/backend/listing_ai` |
| US-32 (e-posta) | Şifre sıfırlama e-postasının gelmesi | elle; `tests/backend/auth` |

## Bulgular (12 Aralık 2026, 22 Aralık'ta güncellendi)

Yerel yığında 23 smoke kontrolü, 44 API senaryosu (+ temizlik) ve 19×2 = 38 Playwright web testi
geçiyor. 12 Aralık entegrasyon taramasında bulunan ve çözülen / açık kalan noktalar:

1. **Çözüldü — Web ilan detayında mesaj panosu ve şikayet düğmeleri eksikti (`US-23`, `US-29`):**
   `ListingDetailPage` organizatöre ve onaylı katılımcılara panoyu göstermiyordu (artık sayfaya
   gömülü, #147); `ReportDialog` da yalnızca kullanıcı profilinde (`PublicProfilePage`) kullanılıp ilan
   ve mesajlara bağlanmamıştı. Her ikisi de eklendi, birim testleri ve W-19 ile doğrulandı.
2. **Çözüldü — Web birim testlerinde paylaşılan `Response.clone()` kaynaklı kararsızlık:**
   `VerifyStudentPage.test.tsx` ve `ReportDialog.test.tsx` dosyalarında modül seviyesinde oluşturulan
   tek `Response` nesnelerinin testler arasında tekrar tekrar `.clone()` edilmesi paralel Vitest
   koşularında `Body has already been consumed` hatası veriyordu; her çağrıda taze `Response`
   üretilecek şekilde düzeltildi (390/390 test kararlı).
3. **Çözüldü — Kişiselleştirilmiş öneri arayüzü (`US-26`):** "Recommended for you" bölümü web ve
   mobile `#141` ile eklendi.
4. **Açık — Mobil cihaz testi (`M-01`..`M-08`, `#37`, `#42`):** Tüm mobil ekranlar `develop`'a merge
   edildi; gerçek cihaz ve push doğrulaması EAS Android development build'ini bekliyor.
5. **Açık — Canlı `E2E (canlı)` test hesapları:** `#136` ile `develop` → `main` release'i çıktı.
   Repo secret'larına `SMOKE_EMAIL*` / `SMOKE_PASSWORD*` tanımlanıp `E2E (canlı)` workflow'u canlı
   sisteme karşı çalıştırılmalı.

### Önceki notlar (4 Aralık 2026)

- **Vercel önizlemeleri test edilemiyor:** Önizleme adresleri Vercel girişiyle korunuyor ve canlı
  API'nin CORS listesinde değil; sürümden önce `develop` yerel yığınla (`local_stack.py`) deneniyor.
- **Mesafe filtresi ilçe merkezine ölçülüyor (FR-13.2):** Gizlilik için bilinçli tasarım; keşif
  sayfasında kullanıcıya not olarak gösteriliyor.
- **Günlük 5 ilan sınırı:** Tam bir çalıştırma (`smoke` 1 + `api` 2 + `web` masaüstü/telefon 2)
  organizatör hesabının günlük 5 ilan sınırını tam kullanır. Aynı gün ikinci çalıştırmada sınır
  dolarsa ilgili adımlar atlanır.
