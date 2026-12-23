# Claude in Chrome ile canlı sistem testleri (#54)

Bu dosyadaki her test, **Claude in Chrome** eklentisine kopyalanıp yapıştırılacak bir
istemdir (prompt). Claude, Chrome'da canlı siteyi kendisi açar, tıklar, yazar ve sonunda
GEÇTİ / KALDI raporu verir. Playwright testlerinin ([`../web/`](../web/)) kapsamadığı akışlar
burada: ilan, katılım, bekleme listesi, mesaj panosu, bildirimler, yoklama ve puanlama,
engelleme, kulüpler, moderasyon, hesap silme, e-posta.

Testler Aleyna Polat'ın geliştirdiği işlere göre gruplandı. Her grubun başında hangi
issue/commit'leri sınadığı yazıyor.

- Web: https://get-in-orpin.vercel.app
- API: https://getin-api.onrender.com (Swagger: `/docs`)

> Render ücretsiz katmanda uyuyor: ilk istek bir dakika kadar sürebilir. Testlerde bunun
> için bekleme payı var.

## Nasıl çalıştırılır

1. Chrome'da Claude in Chrome yan panelini aç. `get-in-orpin.vercel.app` ve
   `getin-api.onrender.com` için site izni ver.
2. Yeni bir Claude sohbeti başlat ve önce aşağıdaki **[Başlangıç mesajı](#başlangıç-mesajı)**
   bloğunu, hesap bilgilerini doldurarak gönder.
3. Ardından testleri sırayla, her seferinde bir blok olarak yapıştır. Bir test önceki testin
   bıraktığı ilanı kullanıyorsa bunu başında söylüyor; aynı sohbette devam et.
4. Her testin sonunda Claude'un verdiği rapor tablosunu bu dosyanın sonundaki
   **[Sonuçlar](#sonuçlar)** tablosuna işle.

### Hesaplar

Üç normal hesap gerekir (e2e README'deki `SMOKE_EMAIL`, `SMOKE_EMAIL_2`, `SMOKE_EMAIL_3`
hesapları kullanılabilir):

| Ad | Rol |
|---|---|
| **A** | Organizatör |
| **B** | Katılımcı |
| **C** | İkinci katılımcı |
| **M** (isteğe bağlı) | Moderatör hesabı. Yoksa moderasyon testlerinin moderatör adımları atlanır. |

Oturum `localStorage`'da tutulduğu için aynı tarayıcıda hesaplar arasında **çıkış yapıp
diğeriyle giriş yaparak** geçilir. Testler bunu Claude'a adım adım söylüyor.

### Kurallar ve sınırlar

- **Günde 5 ilan:** A'nın bir tam çalıştırmada açtığı ilan sayısı 3'tür (L-02, P-03, R-01).
  Aynı gün iki tam çalıştırma yapma.
- **Başlık öneki:** Testlerin açtığı her ilanın başlığı `[chrome-test]` ile başlar ve test
  sonunda iptal edilir (T-99 temizlik testi). Böylece canlıda gerçek ilanlarla karışmaz.
- **Gerçek kullanıcılar:** Claude yalnızca A, B, C, M ve testte açılan geçici hesapla işlem
  yapar. Başka birini şikâyet etmez, engellemez, mesaj yazmaz.
- **Hesap silme ve şikâyet:** Yalnızca o test için açılan geçici hesapla ve test hesapları
  arasında yapılır.
- **Gemini:** L-04 yapay zekâ ile doldurmayı bir kez dener (günlük sınır ve maliyet).

## Başlangıç mesajı

Her yeni Claude in Chrome sohbetinin ilk mesajı. `<...>` yerlerini doldur. Şifreleri bu
dosyaya yazma, yalnızca sohbete yapıştır.

```text
Sen GetIn adlı web uygulamasının canlı sürümünü test eden bir test mühendisisin. Ben sana
sırayla test senaryoları göndereceğim. Her senaryoda:

- Adımları sırayla Chrome'da uygula. Yeni bir sekmede çalış.
- Her "Beklenen" maddesini sayfada gördüğünle karşılaştır. Metinleri birebir kontrol et
  (arayüz İngilizce).
- Bir adım beklenenden farklıysa dur, ekran görüntüsü al, ne gördüğünü yaz ve sonraki
  bağımsız adımlara geç.
- Sonunda şu tabloyu ver: | Adım | Beklenen | Görülen | GEÇTİ/KALDI |. En altta tek satır
  özet: "X/Y GEÇTİ". Varsa tarayıcı konsolundaki hataları da listele.

Ortam:
- Web: https://get-in-orpin.vercel.app
- API: https://getin-api.onrender.com
- API ücretsiz sunucuda uyuyor; ilk istek 60 saniye sürebilir. "Loading…" görürsen
  60 saniyeye kadar bekle, sonra hata say.

Hesaplar (hesap değiştirirken önce sağ üstten/menüden çıkış yap, sonra giriş yap):
- A (organizatör): <e-posta> / <şifre>
- B (katılımcı): <e-posta> / <şifre>
- C (ikinci katılımcı): <e-posta> / <şifre>
- M (moderatör, yoksa "yok" yaz): <e-posta> / <şifre>

Kurallar:
- Açtığın her ilanın başlığı "[chrome-test]" ile başlasın.
- Yalnızca bu hesaplarla ve testlerde açılan geçici hesapla işlem yap. Başka kullanıcıları
  şikâyet etme, engelleme, onlara mesaj yazma.
- Ödeme, gerçek kişisel bilgi ya da şifre değiştirme isteyen bir şey görürsen dur ve bana sor.
- Bir testte açtığın ilanların adreslerini (URL) not et; sonraki testler onları kullanacak.

Hazırsan sadece "Hazırım" yaz.
```

---

## 1. Deploy ve CI (#37, #21)

Sınar: Render/Neon/Vercel production yapılandırması (`55841da`), Brevo e-posta (`22a5098`),
canlı CORS.

### D-01 Canlı sistem ayakta mı (hesap gerekmez)

```text
Test D-01: canlı sistem ayakta mı.

1. https://getin-api.onrender.com/health adresini aç (gerekirse 60 sn bekle).
   Beklenen: JSON yanıt, durum "ok" ya da benzeri sağlıklı bir değer; veritabanı bilgisi
   varsa o da sağlıklı.
2. https://getin-api.onrender.com/docs adresini aç.
   Beklenen: Swagger UI açılıyor. Şu uç nokta gruplarının olduğunu kontrol et ve
   bulduklarını listele: listings, join requests / participation, notifications,
   message board, ratings / attendance, blocks, moderation, clubs, auth, users.
3. https://get-in-orpin.vercel.app adresini aç.
   Beklenen: ana sayfa açılıyor, başlıkta "together" geçiyor, menüde "Discover", "Clubs",
   "Sign in", "Sign up" var.
4. "Discover" sayfasına git.
   Beklenen: "Find your next activity" başlığı; ilanlar ya da "No activities found"
   yükleniyor. Konsolda CORS hatası yok.
5. Sayfayı https://get-in-orpin.vercel.app/discover adresinde yenile (F5).
   Beklenen: 404 değil, aynı sayfa açılıyor (Vercel SPA yönlendirmesi).
6. https://get-in-orpin.vercel.app/yok-boyle-bir-sayfa adresini aç.
   Beklenen: "Page not found".
```

### D-02 Şifre sıfırlama e-postası gidiyor (Brevo)

E-postanın gelip gelmediğine sen bakarsın; A'nın adresi ekibin okuyabildiği bir adres
olmalı. Değilse 4. adımı atla.

```text
Test D-02: şifre sıfırlama ve e-posta.

1. Çıkış yapmış olarak https://get-in-orpin.vercel.app/login aç, "Forgot password?"
   bağlantısına tıkla.
2. Var olmayan bir adres yaz: chrome-test-yok-12345@example.com ve formu gönder.
   Beklenen: adresin var olup olmadığını belli etmeyen genel bir mesaj ("if an account
   exists..." benzeri). Hata mesajı yok.
3. Aynı sayfada A hesabının e-postasını yaz ve gönder.
   Beklenen: 2. adımdakiyle AYNI mesaj (adres var mı belli olmamalı).
4. Bana "A'nın gelen kutusunu kontrol et" diye yaz ve onayımı bekle. Ben e-postanın
   geldiğini ve İngilizce olduğunu söyleyeceğim. (Bağlantıya TIKLAMA, şifreyi değiştirme.)
5. https://get-in-orpin.vercel.app/reset-password?token=gecersiz-token aç.
   Beklenen: yeni şifre girilip gönderildiğinde geçersiz/süresi dolmuş bağlantı için
   anlaşılır bir hata; çökme ya da boş sayfa yok. Şifre olarak "ChromeTest-Gecersiz-1" yaz.
```

---

## 2. Hesap, doğrulama ve profil (#29, #24, #25)

Sınar: okul e-postası doğrulama ve şifre sıfırlama (`d2d5655`), kayıt doğrulamaları.

### V-01 Kayıt formu ve öğrenci doğrulama

```text
Test V-01: kayıt doğrulamaları ve öğrenci doğrulama sayfası.

1. Çıkış yapmış olarak https://get-in-orpin.vercel.app/register aç.
2. Name: "Chrome Test", Email: "chrome-test-kisa@example.com", Password: "123" yaz,
   diğer kutuları işaretleme, "Sign up"a bas.
   Beklenen: kısa şifre ve işaretlenmemiş zorunlu kutular (18 yaş, gizlilik bildirimi)
   için alan hataları; hesap açılmıyor.
3. Gizlilik bildirimi bağlantısı varsa tıkla.
   Beklenen: /privacy sayfası açılıyor ve metin okunuyor (Page not found değil).
4. A hesabıyla giriş yap. E-postayı BÜYÜK HARFLE yaz.
   Beklenen: giriş başarılı (e-posta harf büyüklüğü önemsiz), profil sayfası açılıyor.
5. Profil sayfasında "Student status" alanına bak. Doğrulanmamışsa
   "Verify your student status" bağlantısına tıkla (/profile/verify).
6. "University email" alanına "chrome-test@gmail.com" yaz, "Send verification link"e bas.
   Beklenen: alan adının tanınmadığını söyleyen hata (üniversite alanı değil). Bağlantı
   gönderilmiyor.
7. Profilde "Trust" alanının ve "Member since" bilgisinin göründüğünü kontrol et.
```

---

## 3. İlanlar (#28, #30)

Sınar: ilan oluşturma/düzenleme/iptal API'si (`b89ac76`), haritadan konum seçilen ilan
formu (`4cbc5f9`), saat değişince bildirim.

### L-01 Hatalı ilanlar reddediliyor

```text
Test L-01: ilan formu doğrulamaları. A ile giriş yapmış ol.

1. Menüden "Create listing"e tıkla (/listings/new).
   Beklenen: "Create a listing" başlığı, "Describe your activity" kutusu, form alanları
   (Title, Category, Description, Date, Start time (Istanbul), Duration (minutes),
   Capacity, Difficulty, Meeting point, Cost, Joining) ve "Meeting point map" haritası.
2. Hiçbir şey doldurmadan "Publish listing"e bas.
   Beklenen: zorunlu alanlarda hata, ilan yayımlanmıyor.
3. Title "[chrome-test] gecmis tarih", herhangi bir kategori, kısa bir açıklama, Date olarak
   DÜNÜN tarihi, saat 18:00, süre 60, kapasite 4 gir, haritada İstanbul'da bir noktaya tıkla,
   "Publish listing"e bas.
   Beklenen: geçmiş tarih hatası ("Check the highlighted fields." ya da alan hatası).
4. Tarihi yarın yap, Capacity'yi 1 yap, tekrar dene.
   Beklenen: kapasite hatası (en az 2; ipucu "Including you.").
5. Duration'ı 10 yap (kapasite 4).
   Beklenen: süre hatası (en az 15 dakika).
6. Sayfadan "Cancel" ile çık. Hiçbir ilanın yayımlanmadığını "My listings"te kontrol et.
```

### L-02 Onaylı katılımlı ilan açma, düzenleme

Bu ilan P-01, P-02 ve M-01'de kullanılır.

```text
Test L-02: onaylı katılımlı ilan. A ile giriş yapmış ol.

1. "Create listing" sayfasını aç. Doldur:
   - Title: "[chrome-test] Onayli yuruyus"
   - Category: Hiking ya da listedeki ilk uygun kategori
   - Description: "Chrome testi icin acilan ilan, katilmayin."
   - Date: 3 gün sonrası, Start time: 10:00, Duration: 120, Capacity: 4
   - Difficulty: herhangi biri
   - Meeting point: haritada Maçka Parkı civarına (Şişli/Beşiktaş) tıkla,
     "Meeting point description": "Parkin ana girisi"
   - Cost: Free
   - Joining: organizatör onaylı seçenek (open olmayan)
   - Who can join: Everyone
2. "Publish listing"e bas.
   Beklenen: ilan detay sayfası, "Your listing is published." mesajı; "Joining" alanında
   "The organizer approves requests", "Cost" alanında "Free", "Places" bilgisi.
   Sayfanın URL'ini "ILAN_ONAYLI" olarak not et.
3. "Edit listing"e tıkla. Start time'ı 11:00 yap, "Save changes"e bas.
   Beklenen: detay sayfasında yeni saat 11:00 görünüyor.
4. "My listings" sayfasını aç.
   Beklenen: ilan listede en üstte. Durum filtresi ("Filter by status") çalışıyor.
5. Çıkış yap. Çıkış yapmış olarak ILAN_ONAYLI adresini aç.
   Beklenen: ilan görünüyor, tam buluşma noktası YOK; "The exact meeting point is shared
   with approved participants." yazıyor; "Sign in to join" var.
```

### L-03 Açıklamadan form doldurma (yapay zekâ, #50)

```text
Test L-03: açıklamadan form doldurma. A ile giriş yapmış ol. İlanı YAYIMLAMA.

1. "Create listing" sayfasını aç.
2. "Describe your activity" kutusuna yaz:
   "Next Saturday at 2pm a 90 minute beginner friendly table tennis game in Besiktas for
   4 people, free."
   "Fill the form"a bas.
   Beklenen: "Filling the form…" sonra form alanları dolar (başlık, kategori, tarih
   gelecek Cumartesi, saat 14:00, süre 90, kapasite 4, Free). Ya da "AI is unavailable
   right now. Fill the form manually." / "Daily limit reached..." mesajı; bu durumda
   GEÇTİ ama notunu yaz.
3. Doldurulan alanları tabloya yaz.
4. "Cancel" ile çık, ilan yayımlama.
```

---

## 4. Katılım, onay, bekleme listesi (#34)

Sınar: katılım isteği, onay, bekleme listesi ve ayrılma (`ae6c30e`), askıdaki kullanıcının
yerinin açılması (`cd730fd`), organizatör paneli.

### P-01 İstek gönderme ve onay (L-02'den sonra)

```text
Test P-01: istek ve onay. ILAN_ONAYLI ilanını kullan.

1. B ile giriş yap, ILAN_ONAYLI adresini aç.
   Beklenen: "Participation" bölümünde "The organizer approves each request." ve
   "Request to join" düğmesi. Tam buluşma noktası gizli.
2. "Request to join"e bas.
   Beklenen: "Your request is waiting for the organizer’s decision." ve
   "Withdraw request" düğmesi.
3. "My requests" sayfasını aç.
   Beklenen: ilan beklemede olarak listede.
4. Çıkış yap, A ile giriş yap, ILAN_ONAYLI adresini aç.
   Beklenen: "Join requests" bölümünde B'nin adı, "Approve" ve "Decline" düğmeleri.
5. A olarak kendi ilanında katılma düğmesi olmadığını kontrol et (kendi ilanına istek
   gönderemez).
6. B için "Approve"a bas.
   Beklenen: B katılımcı listesine geçiyor, "Join requests" bölümünde "No pending requests.".
7. Çıkış yap, B ile giriş yap, ILAN_ONAYLI adresini aç.
   Beklenen: "✓ You are going to this activity." ve tam buluşma noktası
   ("Parkin ana girisi" ve "Open on the map") görünüyor; "Leave activity" düğmesi var.
```

### P-02 Ret ve tekrar istek engeli (P-01'den sonra)

```text
Test P-02: ret. ILAN_ONAYLI ilanını kullan.

1. C ile giriş yap, ILAN_ONAYLI adresini aç, "Request to join"e bas.
   Beklenen: istek beklemede.
2. Çıkış yap, A ile giriş yap, ilanda C için "Decline"a bas.
   Beklenen: C bekleyen isteklerden kalkıyor.
3. Çıkış yap, C ile giriş yap, ilanı aç.
   Beklenen: "The organizer declined your request for this activity." ve yeni istek
   gönderme düğmesi YOK. Tam buluşma noktası gizli.
```

### P-03 Açık ilan, bekleme listesi, yer teklifi

Bu testte A ikinci ilanını açar.

```text
Test P-03: açık ilan ve bekleme listesi.

1. A ile giriş yap. Yeni ilan aç:
   Title "[chrome-test] Acik masa tenisi", 4 gün sonra 18:00, süre 60, Capacity 2
   (yani A + 1 kişi), Joining: open (hemen katılım), Free, haritada Beşiktaş'ta bir nokta.
   Yayımla, URL'i "ILAN_ACIK" olarak not et.
   Beklenen: "Joining" alanında "Join right away".
2. Çıkış yap, B ile giriş yap, ILAN_ACIK'ı aç.
   Beklenen: "You join right away while there are free places." ve "Join" düğmesi.
3. "Join"e bas.
   Beklenen: hemen "✓ You are going to this activity." ve tam buluşma noktası görünüyor.
4. Çıkış yap, C ile giriş yap, ILAN_ACIK'ı aç.
   Beklenen: "This activity is full. You can join the waitlist." ve "Join the waitlist".
5. "Join the waitlist"e bas.
   Beklenen: "You are on the waitlist." ve "Leave the waitlist".
6. Çıkış yap, B ile giriş yap, ILAN_ACIK'ı aç, "Leave activity"ye bas, onayda "Yes, leave".
   Beklenen: "You left the activity." (etkinliğe 24 saatten fazla olduğu için son dakika
   iptali olarak YAZILMAMALI). Tam buluşma noktası yine gizli.
7. Çıkış yap, C ile giriş yap, ILAN_ACIK'ı aç.
   Beklenen: "A place is free for you." ve "I'm joining" / "I can't come" düğmeleri.
8. "I'm joining"e bas.
   Beklenen: "✓ You are going to this activity.".
9. Çıkış yap, A ile giriş yap, ILAN_ACIK'ı aç.
   Beklenen: katılımcılarda C var, yanında "· from the waitlist" yazısı.
10. C için "Remove"a bas, onayla.
    Beklenen: C katılımcılardan çıkıyor, "Nobody has joined yet." ya da boş liste.
```

---

## 5. Bildirimler (#42)

Sınar: uygulama içi bildirimler (`1344602`), kullanıcı adının okunurken eklenmesi
(`3e9108b`), İngilizce bildirim metinleri (`0580121`, NFR-10.2).

### N-01 Bildirimler sayfası (P-01…P-03'ten sonra)

```text
Test N-01: bildirimler.

1. A ile giriş yap, "Notifications" sayfasını aç (/notifications).
   Beklenen: B'nin ve C'nin katılma isteği, B'nin ayrılması, C'nin bekleme listesinden
   katılması ile ilgili bildirimler. Her bildirimde kişinin GÜNCEL adı yazıyor.
2. Tüm bildirim metinlerinin İngilizce olduğunu kontrol et. Türkçe kelime içeren
   bildirim varsa KALDI say ve metni yaz.
3. Okunmamış bir bildirimde "Mark as read"e bas.
   Beklenen: bildirimin "(unread)" işareti kalkıyor.
4. Filtreyi okunmamışlara al, sonra "Mark all as read"e bas.
   Beklenen: "No unread notifications." ya da "You are all caught up.".
5. Çıkış yap, B ile giriş yap, bildirimleri aç.
   Beklenen: ILAN_ONAYLI isteğinin onaylandığı ve ILAN_ONAYLI saatinin değiştiği
   (10:00 → 11:00, L-02'de değişiklik onaydan önceyse bu bildirim olmayabilir; notunu yaz)
   bildirimleri. İngilizce.
6. Çıkış yap, C ile giriş yap, bildirimleri aç.
   Beklenen: ILAN_ONAYLI'da reddedildiği, ILAN_ACIK'ta yerin teklif edildiği ve
   organizatörün kendisini çıkardığı bildirimleri. İngilizce.
7. Herhangi bir bildirime tıkla.
   Beklenen: ilgili ilanın sayfası açılıyor.
```

---

## 6. Mesaj panosu (#45)

Sınar: ilan mesaj panosu (`efee79e`).

### M-01 Pano erişimi ve mesaj silme (P-02'den sonra)

```text
Test M-01: mesaj panosu. ILAN_ONAYLI ilanını kullan (B onaylı, C reddedilmiş).

1. B ile giriş yap, ILAN_ONAYLI'yı aç.
   Beklenen: "Message board" bölümü görünüyor ("No messages yet." olabilir).
2. "Write a message…" kutusuna "[chrome-test] B'den merhaba" yaz, "Send"e bas.
   Beklenen: mesaj B'nin adıyla ve İstanbul saatiyle listede.
3. İkinci mesaj yaz: "[chrome-test] B silinecek mesaj", gönder, sonra bu mesajda
   "Delete your message"a bas.
   Beklenen: ikinci mesaj kalkıyor, ilki duruyor.
4. Çıkış yap, C ile giriş yap, ILAN_ONAYLI'yı aç.
   Beklenen: pano içeriği görünmüyor; "Only the organizer and approved participants can
   see the message board." yazıyor.
5. C olarak https://get-in-orpin.vercel.app/listings/<ILAN_ONAYLI id>/board adresini
   doğrudan aç.
   Beklenen: mesajlar yine görünmüyor.
6. Çıkış yap, A ile giriş yap, ILAN_ONAYLI'yı aç.
   Beklenen: B'nin mesajı görünüyor. A, "[chrome-test] A'dan cevap" yazıp gönderebiliyor.
7. A olarak B'nin mesajını sil (organizatör başkasının mesajını silebilir).
   Beklenen: B'nin mesajı kalkıyor ya da kaldırıldı olarak görünüyor.
```

---

## 7. Yoklama, puanlama, güven puanı, engelleme, no-show itirazı (#49, #47)

Sınar: backend (`51f3d27`), web ekranları (`99be6c5`), engellenen kullanıcının ilanının
önerilmemesi (`be617db`).

Yoklama etkinlik **bittikten sonra** açılır. Bu yüzden R-01 iki parçadır: önce kısa bir
etkinlik açılır, ~35 dakika sonra ikinci parça çalıştırılır.

### R-01a Kısa etkinlik açma

```text
Test R-01a: kısa etkinlik. A ilan açar, B ve C katılır.

1. A ile giriş yap, yeni ilan aç:
   Title "[chrome-test] Kisa etkinlik", Date BUGÜN, Start time şu anki İstanbul saatinden
   15 dakika sonrası (5'e yuvarla), Duration 15, Capacity 4, Joining open, Free,
   haritada bir nokta. Yayımla, URL'i "ILAN_KISA" olarak not et.
2. Çıkış yap, B ile giriş yap, ILAN_KISA'da "Join"e bas.
   Beklenen: hemen katıldı. (Etkinlik 24 saatten yakın: ayrılırsa son dakika iptali olur,
   AYRILMA.)
3. Çıkış yap, C ile giriş yap, ILAN_KISA'da "Join"e bas.
   Beklenen: hemen katıldı.
4. Bana etkinliğin bitiş saatini (başlangıç + 15 dk) İstanbul saatiyle yaz. Bu saatten
   sonra R-01b'yi göndereceğim.
```

### R-01b Yoklama, puanlama, itiraz (etkinlik bittikten sonra)

```text
Test R-01b: etkinlik sonrası. ILAN_KISA ilanını kullan; etkinlik bitmiş olmalı.

1. A ile giriş yap, ILAN_KISA'yı aç.
   Beklenen: "Attendance" bölümü, B ve C için "Attended" / "No-show" seçenekleri,
   "Save attendance".
2. B'yi "Attended", C'yi "No-show" seç, "Save attendance"e bas.
   Beklenen: "Attendance saved.".
3. "Ratings" bölümünde B için bir puan seç, "Rate"e bas.
   Beklenen: B'nin yanında "✓ Rated". C puanlanamıyor ya da listede yok (gelmedi).
4. Çıkış yap, B ile giriş yap, ILAN_KISA'yı aç.
   Beklenen: "Ratings" bölümünde A'yı puanlayabiliyor. A'ya puan ver, "✓ Rated" gör.
5. Aynı kişiyi tekrar puanlamaya çalış.
   Beklenen: mümkün değil (düğme yok ya da "already rated" hatası).
6. Çıkış yap, C ile giriş yap, ILAN_KISA'yı aç.
   Beklenen: no-show olarak işaretlendiğini ve "If you were there, tell the moderators
   what happened." metnini görüyor.
7. İtiraz kutusuna "[chrome-test] Test itirazi, oradaydim." yaz, "Send dispute"a bas.
   Beklenen: "Your dispute was sent to the moderators. You will be notified of their
   decision.". Tekrar göndermeye çalışınca ikinci itiraz kabul edilmiyor.
8. C'nin profil sayfasında "Trust" alanını not et. A'nın herkese açık profilinde
   (/users/<A id>) "Trust" alanını not et.
```

### B-01 Engelleme ve engeli kaldırma

```text
Test B-01: engelleme. B ve C arasında yapılır.

1. B ile giriş yap. ILAN_KISA ya da ILAN_ACIK sayfasında C'nin adına tıklayarak C'nin
   herkese açık profilini aç (/users/<C id>).
   Beklenen: profilde C'nin e-postası GÖRÜNMÜYOR. "Trust" alanı, "Block <C adı>" ve
   "Report user" düğmeleri var.
2. "Block <C adı>"ye bas, açıklamayı oku, "Yes, block"a bas.
   Beklenen: düğme "Unblock" oluyor.
3. B'nin kendi profil sayfasına git (/profile), "Blocked users" bölümünü bul.
   Beklenen: C listede.
4. Çıkış yap, C ile giriş yap, Discover'da A'nın "[chrome-test]" ilanlarından birini aç
   (C'nin B ile ortak olduğu). Not et: C, B'nin olduğu katılımcı listesinde B'yi
   görüyor mu, B'ye bir şey yapabiliyor mu.
5. Çıkış yap, B ile giriş yap, /profile'da "Blocked users" içinde C için "Unblock"a bas.
   Beklenen: "You have not blocked anyone.".
```

---

## 8. Moderasyon (#51)

Sınar: moderasyon paneli API'si (`1126b1d`), askıya almanın şikâyetleri kapatması
(`967bb19`).

### MO-01 Erişim ve şikâyet

```text
Test MO-01: moderasyon.

1. A ile giriş yap, https://get-in-orpin.vercel.app/moderation aç.
   Beklenen: "Access denied" ve "Only moderators can open this page.". Menüde
   "Moderation" bağlantısı yok.
2. A olarak C'nin herkese açık profilini aç, "Report user"a bas.
   Beklenen: "Report user" penceresi, "Reason" seçimi. Sebep seçmeden "Send report"a
   basınca "Choose a reason.".
3. Bir sebep seç, yorum olarak "[chrome-test] Test sikayeti, dikkate almayin." yaz,
   "Send report"a bas.
   Beklenen: "Thank you. Moderators will review your report.".
4. Aynı kullanıcıyı tekrar şikâyet et.
   Beklenen: "You have already reported this. Your report has already been received.".
5. M hesabı "yok" ise burada bitir. Varsa: çıkış yap, M ile giriş yap, menüden
   "Moderation"a tıkla.
   Beklenen: "Queue" başlığı, "Moderation sections" içinde Queue, Suspended users,
   Domains, Keywords, Audit log.
6. Kuyrukta A'nın C hakkındaki "[chrome-test]" şikâyetini ve C'nin R-01b'deki no-show
   itirazını ("Attendance decision") bul.
   - Şikâyette "Dismiss report"a bas. Beklenen: "Report dismissed.".
   - İtirazda "Reject dispute"a bas. Beklenen: "Dispute rejected.".
   Hesap askıya alma ya da ban'e BASMA.
7. "Audit log" sekmesini aç.
   Beklenen: az önceki iki karar, M'nin adıyla ve zamanıyla listede.
8. Çıkış yap, C ile giriş yap, bildirimlerde itirazının reddedildiği bildirimini gör
   (İngilizce).
```

---

## 9. Kulüpler (#40, #51, #110)

Sınar: kulüp üyeliği, yöneticiler ve resmi etkinlikler (`a742788`), kulüp başvurusu ve
moderatör onayı (`943a048`), kulüp yöneticisinin kulübün üniversitesinde doğrulanmış
öğrenci olması (`ab3552f`).

### CL-01 Kulüp listesi ve başvuru kısıtı

```text
Test CL-01: kulüpler.

1. Çıkış yapmış olarak https://get-in-orpin.vercel.app/clubs aç.
   Beklenen: "Clubs" başlığı, "Student clubs and their official events.", arama kutusu
   ("Search by name"). Kulüp varsa liste, yoksa "No clubs yet.".
2. Kulüp varsa birine tıkla.
   Beklenen: kulüp sayfası, "Upcoming events" bölümü ("No upcoming official events."
   olabilir), "Members" bölümü (Admin/Member etiketleri), "Membership" bölümü.
   Var olmayan bir kulüp: /clubs/00000000-0000-0000-0000-000000000000 →
   "Club not found".
3. A ile giriş yap (doğrulanmamış öğrenci). /clubs/new aç ya da "Request a club"a tıkla.
   Beklenen: "Verification required" ve "Verify your school email" bağlantısı; kulüp
   başvuru formu gönderilemiyor.
4. A olarak kulüp sayfasında üyelik isteği gönderilebiliyorsa gönderme, sadece
   düğmenin metnini ve kısıt mesajını yaz (gerçek kulübe istek atma).
5. "Create listing" sayfasında "Post as official club event" alanına bak.
   Beklenen: A hiçbir kulübün yöneticisi değilse resmi etkinlik seçeneği yok ya da
   "You can post official events only for active clubs you manage." yazıyor.
```

---

## 10. Hesap silme (#25)

Sınar: hesap silme API'si (`efb6937`), silmenin geçmiş katılımları bozmaması ve silinen
hesaba bildirim yazılmaması (`ba664f2`).

Bu test yeni, geçici bir hesap açar ve onu siler. Kayıt e-posta göndermez.

### X-01 Geçici hesabı silme (P-01'den sonra)

```text
Test X-01: hesap silme. ILAN_ONAYLI ilanını kullan.

1. Çıkış yap. /register'da yeni hesap aç:
   Name "Chrome Gecici", Email "chrome-test-gecici-<bugünün tarihi YYYYMMDD>-<rastgele 4
   rakam>@example.com", Password "ChromeTest-2026!", zorunlu kutuları işaretle.
   Beklenen: hesap açılıyor, giriş yapılmış.
2. ILAN_ONAYLI'ya "Request to join" gönder.
3. Çıkış yap, A ile giriş yap, "Chrome Gecici"yi onayla.
4. Çıkış yap, geçici hesapla giriş yap. ILAN_ONAYLI panosuna "[chrome-test] Gecici
   hesaptan mesaj" yaz.
5. /profile sayfasında "Delete account" bölümünü bul. Metinleri oku:
   "This is permanent and cannot be undone.", mesajların "Deleted user" olarak kalacağı.
6. Şifre yazmadan "Delete my account"a bas. Beklenen: "Enter your password.".
7. Şifreyi yaz ("ChromeTest-2026!"), "Delete my account"a bas.
   Beklenen: "Your account has been deleted." ve çıkış yapılmış durum.
8. Aynı e-posta ve şifreyle giriş yapmayı dene. Beklenen: giriş başarısız.
9. A ile giriş yap, ILAN_ONAYLI'yı aç.
   Beklenen: panoda geçici hesabın mesajı "Deleted user" adıyla duruyor; katılımcı
   listesinde geçici hesap yok ya da silinmiş olarak görünüyor; sayfa hatasız açılıyor.
   A'nın bildirimlerinde geçici hesapla ilgili bildirimler hatasız görünüyor.
```

---

## 11. Temizlik

### T-99 Test ilanlarını iptal et (en sonda)

```text
Test T-99: temizlik.

1. A ile giriş yap, "My listings" sayfasını aç.
2. Başlığı "[chrome-test]" ile başlayan ve iptal edilmemiş her ilanı aç, "Cancel listing"e
   bas, "Participants and people on the waitlist will be notified." metnini gör,
   "Confirm cancellation"a bas. Başka hiçbir ilana dokunma.
   Beklenen: her ilan iptal edildi olarak görünüyor.
3. Discover'da "[chrome-test]" ara.
   Beklenen: "No activities found" (iptal edilenler aramada çıkmaz).
4. Çıkış yap, B ile giriş yap, bildirimlerde ilan iptali bildirimlerini gör (İngilizce).
5. B ve C'nin "Blocked users" listesinin boş olduğunu kontrol et. Çıkış yap.
6. Son olarak bu oturumda çalıştırılan tüm testlerin özet tablosunu ver:
   | Test | GEÇTİ adım / toplam | Kalan sorunlar |.
```

---

## Chrome'da denenemeyenler

| İş | Neden | Nerede denenir |
|---|---|---|
| Mobil ekranlar (#27, #31, #39, #42, #43, #44, #46, #47, #50) | Expo uygulaması tarayıcıda çalışmıyor | Android build, [`../README.md`](../README.md) mobil kontrol listesi (M-01…M-08). Aynı backend akışları yukarıda web üzerinden deneniyor. |
| Push bildirimi ve bildirim tercihleri (#42) | Webde arayüzü yok, cihaz token'ı gerekir | Mobil M-05; API senaryoları A-37, A-38 |
| CI (#21) | Tarayıcı testi değil | GitHub Actions; PR kontrolleri |
| Hatırlatmalar (2 saat / 24 saat), teklif süresi dolması | Zaman beklemek gerekir | `tests/backend/notifications`, `participation` |
| Hesap askıya alma / ban (#51) | Canlıda gerçek hesabı etkiler | `tests/backend/moderation_panel` |
| Kulüp onayı ve kulüp yöneticisi kısıtı (#110) | Gerçek okul e-postasıyla doğrulanmış öğrenci gerekir | `tests/backend/clubs` |

## Sonuçlar

Her çalıştırmadan sonra bir satır ekle.

| Tarih | Test | Sonuç | Deneyen | Not |
|---|---|---|---|---|
| | D-01 | | | |
| | D-02 | | | |
| | V-01 | | | |
| | L-01 | | | |
| | L-02 | | | |
| | L-03 | | | |
| | P-01 | | | |
| | P-02 | | | |
| | P-03 | | | |
| | N-01 | | | |
| | M-01 | | | |
| | R-01a/b | | | |
| | B-01 | | | |
| | MO-01 | | | |
| | CL-01 | | | |
| | X-01 | | | |
| | T-99 | | | |
