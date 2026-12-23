# Claude in Chrome ile görsel kontrol (#54)

Bu dosya, **Claude in Chrome** eklentisine yapıştırılan kısa bir kontrol listesidir. Claude,
canlı sitede bir test kullanıcısı gibi gezer ve testlerin yakalayamadığı şeylere bakar:
bozuk görünüm, okunmayan metin, kafa karıştıran akış, konsol hataları.

İlan, katılım, bekleme listesi, mesaj panosu, bildirim, engelleme, hesap silme ve yoklama
akışları **Playwright** ile otomatik deneniyor ([`../web/specs/flows.spec.ts`](../web/specs/flows.spec.ts),
[`../web/specs/attendance.spec.ts`](../web/specs/attendance.spec.ts)). Bu akışlar birden çok
hesap ve çok sayıda giriş gerektirdiği için burada tekrarlanmıyor.

- Web: https://get-in-orpin.vercel.app
- API: https://getin-api.onrender.com (Swagger: `/docs`)

## Nasıl çalıştırılır

1. Chrome'da Claude in Chrome panelini aç. `get-in-orpin.vercel.app` ve
   `getin-api.onrender.com` için site izni ver.
2. Yeni bir sohbette aşağıdaki **Başlangıç mesajı**nı, A hesabının e-postasını yazarak gönder.
3. G-01 … G-04'ü sırayla aynı sohbete yapıştır.
4. Claude in Chrome şifre yazmaz. Girişte e-postayı yazıp durur; şifreyi sen girip
   "devam" yazarsın. Bütün liste boyunca **bir kez** giriş yapılır (G-02'nin başında).
   Şifreyi Chrome'un şifre yöneticisine kaydedersen otomatik doldurman yeter.
5. Sonuçları en alttaki tabloya işle.

Canlıya yazan tek işlem şifre sıfırlama isteğidir (G-01). İlan yayımlanmaz, mesaj
gönderilmez, kimse şikâyet edilmez. Bu yüzden ayrıca onay gerekmez.

## Başlangıç mesajı

```text
Sen GetIn adlı web uygulamasının canlı sürümüne bakan bir test kullanıcısısın. Sana sırayla
kısa kontrol listeleri göndereceğim. Her listede:

- Adımları yeni bir sekmede sırayla uygula. Arayüz İngilizce.
- "Beklenen" maddelerini sayfada gördüğünle karşılaştır.
- Ayrıca kendin de bak: üst üste binen ya da taşan öğeler, okunmayan (kontrastı düşük)
  metin, çalışmayan bağlantı, anlamsız ya da Türkçe-İngilizce karışık metin, uzun süre
  dönen yükleme, tarayıcı konsolundaki hatalar.
- Sonunda şu tabloyu ver: | Adım | Beklenen | Görülen | GEÇTİ/KALDI |. Altına "Ayrıca
  gördüklerim" başlığıyla beklenmeyen bulguları ve ekran görüntülerini ekle.

Ortam:
- Web: https://get-in-orpin.vercel.app
- API: https://getin-api.onrender.com (ücretsiz sunucu uyuyor; ilk istek 60 sn sürebilir)

Hesap: A = <e-posta>. Şifreyi ben gireceğim: giriş sayfasında e-postayı yaz ve dur.

Kurallar: İlan yayımlama, mesaj gönderme, katılma isteği, şikâyet, engelleme ve profil
değişikliği YAPMA; formları doldurup bakabilirsin ama göndermeden çık. Başka bir şey
gerekirse dur ve bana sor.

Hazırsan "Hazırım" yaz.
```

## G-01 Ziyaretçi olarak (giriş yok)

Sınar: deploy (#37), CORS, Brevo e-posta (#37), Vercel yönlendirmesi.

```text
Kontrol G-01: ziyaretçi olarak gezinti. Giriş yapma.

1. https://getin-api.onrender.com/health → JSON, "status": "ok".
2. https://getin-api.onrender.com/docs → Swagger açılıyor. listings, participation,
   notifications, message-board, ratings, moderation, clubs gruplarının olduğunu yaz.
3. https://get-in-orpin.vercel.app → ana sayfa. Menüde Discover, Clubs, Sign in, Sign up.
   Açık/koyu tema düğmesine bas; iki temada da metinler okunuyor mu bak.
4. Discover → "Find your next activity". Liste ve harita görünümü arasında geç; haritada bir
   ilana tıkla, "View details" ile detayına git. Detayda tam buluşma noktası yerine
   "The exact meeting point is shared with approved participants." yazıyor.
5. Discover'da bir kategori ve mesafe filtresi dene. Mesafe filtresinde "Measured from the
   centre of each district." notu var mı?
6. /discover adresinde sayfayı yenile → aynı sayfa (404 değil).
   /yok-boyle-bir-sayfa → "Page not found".
7. Clubs → "Student clubs and their official events."; varsa bir kulübü aç, bölümlerin
   (Upcoming events, Members) düzgün göründüğüne bak.
8. /register → formu boş gönder; alan hataları anlaşılır mı? Gizlilik bildirimi bağlantısı
   /privacy'yi açıyor mu? Formu gönderme.
9. /login → "Forgot password?" → A'nın e-postasını yaz ve gönder. Adresin var olup
   olmadığını belli etmeyen bir mesaj çıkmalı. Sonra bana "A'nın gelen kutusuna bak" yaz;
   ben e-postanın geldiğini ve İngilizce olduğunu söyleyeceğim. Bağlantıya tıklama.
10. Tarayıcı penceresini dar (telefon genişliği, ~400 px) yap ya da yapamıyorsan söyle.
    Ana sayfa, Discover ve bir ilan detayında menü ve içerik taşıyor mu bak.
```

## G-02 A ile giriş, profil ve doğrulama

Sınar: okul e-postası doğrulama (#29), profil, güven puanı (#49).

```text
Kontrol G-02: A ile giriş.

1. /login'i aç, A'nın e-postasını yaz ve dur. Şifreyi ben girip "devam" yazacağım.
2. Profil sayfası: ad, "Member since", "Trust", "Student status" alanları düzgün mü?
   "Blocked users" ve "Delete account" düğmeleri var mı? (Basma.)
3. Doğrulanmamışsa "Verify your student status" → "University email" alanına
   chrome-test@gmail.com yaz, "Send verification link"e bas. Alan adının tanınmadığını
   söyleyen anlaşılır bir hata çıkmalı.
4. /profile/edit → formun düzgün göründüğüne bak, "Cancel" ile çık (kaydetme).
5. /users/00000000-0000-0000-0000-000000000000 → "User not found".
```

## G-03 İlan formu ve yapay zekâ ile doldurma (yayımlamadan)

Sınar: haritalı ilan formu (#30), açıklamadan form doldurma (#50).

```text
Kontrol G-03: ilan formu. A ile giriş yapmış ol. HİÇBİR İLANI YAYIMLAMA.

1. Menüden "Create listing". Formun bütün alanları ve "Meeting point map" haritası düzgün
   görünüyor mu? Harita döşemeleri yükleniyor mu?
2. Haritaya tıkla → altında "Selected: <enlem>, <boylam>" çıkıyor ve haritada işaret var.
3. "Describe your activity" kutusuna yaz: "Next Saturday at 2pm a 90 minute beginner
   friendly table tennis game in Besiktas for 4 people, free." → "Fill the form".
   Beklenen: alanlar doluyor (başlık, kategori, gelecek Cumartesi, 14:00, 90 dk, 4 kişi,
   Free) ya da "AI is unavailable right now..." / "Daily limit reached..." mesajı.
   Hangi alanların nasıl dolduğunu yaz; yanlış dolan alan varsa belirt.
4. Formu GÖNDERME. Sayfadan "Cancel" ile çık.
5. "My listings" ve "My requests" sayfaları düzgün açılıyor mu? (Boş olabilir.)
```

## G-04 Bildirimler, moderasyon ve kulüp kısıtları

Sınar: bildirimler (#42, NFR-10.2), moderasyon erişimi (#51), kulüp başvurusu (#51, #110).

```text
Kontrol G-04: A ile giriş yapmış ol.

1. /notifications → liste ya da "No notifications yet.". Bildirim varsa: metinler
   İngilizce mi, tarih/saat anlaşılır mı, "View listing" bağlantısı çalışıyor mu?
   "Mark as read" / "Mark all as read"e BASMA, sadece bak.
2. /moderation → "Access denied" ve "Only moderators can open this page.". Menüde
   "Moderation" bağlantısı yok. (A moderatörse bunu yaz ve sadece sekmelere bak, işlem yapma.)
3. /clubs/new → A doğrulanmış öğrenci değilse "Verification required" ve
   "Verify your school email" bağlantısı. Formu gönderme.
4. Sağ üstten çıkış yap → menüde "Sign in" görünüyor; /profile açılınca girişe yönleniyor.
```

## Sonuçlar

| Tarih | Kontrol | Sonuç | Deneyen | Ayrıca görülenler |
|---|---|---|---|---|
| | G-01 | | | |
| | G-02 | | | |
| | G-03 | | | |
| | G-04 | | | |
