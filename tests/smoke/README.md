# Smoke testleri (#54)

`smoke.py`, canlı sistemin (Render'daki API, Neon veritabanı, Vercel'deki web) ayakta olduğunu
ve temel akışların uçtan uca çalıştığını birkaç saniyede gösterir. Her deploy'dan sonra ve demo
öncesinde çalıştırın. Sadece Python 3 standart kütüphanesini kullanır; `pip install` gerekmez.

```bash
python tests/smoke/smoke.py
```

Başarısız kontrol varsa çıkış kodu 1 olur. Render'ın ücretsiz planı boştayken uyuduğu için
ilk istek bir dakikaya kadar sürebilir; betik önce API'yi uyandırır.

## Ne kontrol ediliyor

**Okuma kontrolleri** (her zaman, veritabanına yazmaz):

- `/health` ve `/health/db`: API ayakta ve veritabanına bağlanabiliyor.
- Kategoriler, üniversiteler ve ilan araması yanıt veriyor.
- Oturumsuz istek ve yanlış şifreyle giriş `401` alıyor.
- `/openapi.json` yayında.

**Web kontrolleri** (`--no-web` ile atlanır):

- Ana sayfa açılıyor.
- `/listings/new` gibi derin bağlantılar sayfa yenilenince 404 vermiyor.
- Web'in JS dosyası canlı API adresini kullanıyor.
- API, web adresine CORS izni veriyor.

**Yazan akış** (yalnızca test hesabı verilirse):

1. Organizatör giriş yapar ve `/users/me` doğru hesabı döner.
2. 30 gün sonrası için `[smoke]` başlıklı, onaylı katılımlı bir ilan açar.
3. İlan oturumsuz görüntülenir ve tam konum gizlidir.
4. İlan aramada çıkar ve düzenlenebilir.
5. İkinci hesap verildiyse:
   - Katılımcı istek gönderir.
   - Organizatör isteği görür ve uygulama içi bildirim alır.
   - Organizatör isteği onaylar; katılımcı listede görünür ve e-postası gizlidir.
   - Katılımcı isteğini geri çeker.
6. İlan iptal edilir ve iki hesap çıkış yapar. Çıkıştan sonra token geçersizdir.

İlan, bir kontrol düşse de iptal edilir. İptal edilen ilanlar aramada çıkmaz ama veritabanında
kalır; başlıklarındaki `[smoke]` ön ekiyle ayırt edilir.

## Test hesapları

Yazan akış için canlıda iki hesap gerekir. Bunları bir kez web arayüzünden açın; betik hesap
oluşturmaz. Ekibin erişebildiği adresler kullanın (şifre sıfırlama gerekirse e-posta oraya gider).
Bu hesaplarla gerçek ilan açmayın.

```bash
SMOKE_EMAIL=... SMOKE_PASSWORD=... \
SMOKE_EMAIL_2=... SMOKE_PASSWORD_2=... \
python tests/smoke/smoke.py
```

Şifreleri repoya yazmayın. GitHub'da repo secret olarak saklanırlar (aşağıya bakın).

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `SMOKE_API_URL` | `https://getin-api.onrender.com` | `--api` ile de verilebilir |
| `SMOKE_WEB_URL` | `https://get-in-orpin.vercel.app` | `--web` ile de verilebilir |
| `SMOKE_EMAIL`, `SMOKE_PASSWORD` | – | Organizatör hesabı; yoksa yazan akış atlanır |
| `SMOKE_EMAIL_2`, `SMOKE_PASSWORD_2` | – | Katılımcı hesabı; yoksa katılma akışı atlanır |
| `SMOKE_DEBUG` | – | Doluysa beklenmeyen hatalarda traceback yazar |

`--read-only` verilirse hesap bilgisi olsa da veritabanına yazılmaz.

Yerel backend'e karşı çalıştırmak için:
`python tests/smoke/smoke.py --api http://localhost:8000 --no-web`.

## GitHub Actions

`.github/workflows/smoke.yml`, Actions sekmesinden **Smoke (canlı)** > **Run workflow** ile
elle başlatılır. API ve web adresi formda değiştirilebilir. Hesap bilgileri repo secret'larından
okunur: `SMOKE_EMAIL`, `SMOKE_PASSWORD`, `SMOKE_EMAIL_2`, `SMOKE_PASSWORD_2`. Secret
tanımlanmamışsa yalnızca okuma ve web kontrolleri çalışır.

## Betiğin kendi testleri

`tests/backend/smoke/test_smoke_script.py`, aynı akışı canlı sistem yerine uygulamanın kendisine
(bellek içi SQLite) karşı çalıştırır. Böylece API değişip betik kırılırsa backend testlerinde
görülür. Bu testler normal backend test paketiyle birlikte çalışır.

## Kapsam dışı

Aşağıdakiler bu betikte yok, #54'ün elle yapılan uçtan uca senaryolarında denenmeli:

- Mobil uygulama (EAS build).
- Şifre sıfırlama e-postası (Brevo).
- Açıklamadan ilan formu doldurma ve öneriler (Gemini).
- Moderasyon paneli, kulüpler, öğrenci doğrulama.
- Push bildirimleri.
- Yoklama ve puanlama: etkinliğin bitmesini beklemek gerekiyor.
