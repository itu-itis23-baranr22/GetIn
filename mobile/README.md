# GetIn Mobile

React Native + Expo + TypeScript mobil istemcisi (Android ve iOS).
Expo Router ile Discover, My Activities, Notifications ve Profile sekmeleri arasında
geçiş yapılır. Profile sekmesinde hesap açılır, oturum yönetilir ve profil düzenlenir.

Girişten sonra (#47):

- **My Activities:** düzenlediğin ve onaylı katıldığın, tamamlanmış etkinlikler.
  Birine dokununca etkinlik ekranı açılır: organizatör yoklama alır (geldi / gelmedi),
  katılımcılar birbirini 1–5 yıldızla puanlar, no-show işaretlenen itiraz eder.
- **Kullanıcı profili:** adlara dokununca açılır; güven puanı, "Often cancels"
  uyarısı ve engelleme / engeli kaldırma.
- **Profile:** kendi güven puanın ve engellediğin kullanıcılar.

## Fiziksel cihazda çalıştırma

1. GetIn repo kökünden `cd mobile` ile mobil klasöre geç.
2. `node --version` ile takımın kullandığı Node 22.23.5 sürümünü doğrula.
   `fnm` kullanıyorsan `fnm use 22.23.5` bu sürümü seçer.
3. İlk kurulumda veya lockfile değiştiğinde `npm ci` ile bağımlılıkları yükle.
4. Telefona SDK 58 uyumlu Expo Go yükle. Bilgisayarı ve telefonu aynı Wi-Fi ağına bağla.
5. `npm start -- --go` ile geliştirme sunucusunu başlat. Android'de Expo Go'dan,
   iPhone'da Kamera uygulamasından terminaldeki QR kodu okut. iPhone'da giriş
   istenirse bilgisayarda `npx expo login` ve telefonda Expo Go ile aynı hesabı kullan.
6. Discover açıldığında sırayla My Activities, Notifications, Profile ve Discover'a
   dokun. Her geçişte başlığı, açıklamayı ve etkin sekme işaretini kontrol et.
   TalkBack veya VoiceOver ile sekme adlarını ve seçili durumunu da kontrol edebilirsin.
7. Sunucuyu kapatmak için terminalde Ctrl+C kullan.

Profile sekmesinden kayıt olup giriş yapabilirsin. Uygulamayı yeniden açınca
oturum Expo SecureStore'dan geri yüklenir ve API ile doğrulanır. Görünen ad,
bio, ilgi alanları ve deneyim seviyesi Profile sekmesinden düzenlenebilir.

Uygulama `EXPO_PUBLIC_API_URL` adresinden backend'e bağlanır
(varsayılan `http://localhost:8000`). Fiziksel cihazda `localhost` telefonun
kendisidir. Örneğin PowerShell'de backend'i çalıştıran bilgisayarın ağ
adresini ayarla ve Expo'yu başlat.

```powershell
$env:EXPO_PUBLIC_API_URL = 'http://192.168.1.20:8000'
npm start -- --go
```

### Android development ve preview build (EAS, #37 / #42)

Expo Go, SDK 53'ten beri Android'de push desteklemiyor; push ve Google haritası için
GetIn'e ait native build gerekiyor. Proje `getin-itu` Expo organizasyonuna aittir,
Android paket adı `edu.itu.getin`.

| Dosya | Görevi |
|---|---|
| `app.json` | Temel ayarlar: `owner`, `android.package`, `extra.eas.projectId` (`eas init` yazar) |
| `app.config.js` | `GOOGLE_SERVICES_JSON` ve `GOOGLE_MAPS_API_KEY` ortam değişkenlerini ekler |
| `eas.json` | `development` (dev client + Metro) ve `preview` (Metro'suz) APK profilleri, ikisinde de API adresi `https://getin-api.onrender.com` |

Kimlik bilgileri Git'e girmez:

- **`google-services.json`** (Firebase Android uygulama ayarı): Expo panelinde
  Project → Environment variables altında, `development` ve `preview` ortamlarına
  `GOOGLE_SERVICES_JSON` adıyla **file** türünde yüklenir. Yerelde denemek için
  `mobile/google-services.json` olarak durabilir; `.gitignore` onu dışarıda tutar.
- **FCM v1 service account JSON** (sunucu yetkisi taşır): Firebase Console →
  Project settings → Service accounts'tan üretilir ve `npx eas-cli credentials`
  → Android → *Google Service Account* → *Push Notifications (FCM V1)* ile EAS'e
  yüklenir. Backend'in Firebase anahtarına ihtiyacı yok: backend Expo Push servisine
  yazar, FCM'e Expo iletir.
- **`GOOGLE_MAPS_API_KEY`**: Maps SDK for Android anahtarı. Google Cloud'da paket adı
  ve imzalayan sertifikanın SHA-1'iyle kısıtlanır (`npx eas-cli credentials` →
  Android → keystore bilgisi SHA-1'i gösterir). Expo panelinde `development` ve
  `preview` ortamlarına *sensitive* değişken olarak girilir. Anahtar yoksa build
  alınır ama Android'de harita açılmaz.

Build ve kurulum:

```sh
npx eas-cli build --platform android --profile development   # dev client, Metro ile
npx eas-cli build --platform android --profile preview       # Metro'suz, demo için
```

Build bitince EAS sayfasındaki QR kod veya bağlantıyla APK telefona kurulur.
Development build'e bağlanmak için `EXPO_PUBLIC_API_URL=https://getin-api.onrender.com npx expo start --dev-client`
çalıştırılır. Preview APK doğrudan bulut API'ye bağlanır. Cihaz testinden önce
`https://getin-api.onrender.com/health` açılarak Render örneği uyandırılmalı.

Uygulama giriş yapınca bildirim izni ister ve cihazın Expo push token'ını
`POST /users/me/push-tokens` ile kaydeder; çıkışta token silinir.
Notifications sekmesindeki "Notification settings" ekranı şunları sağlar:

- Cihazı yeniden kaydetme.
- Bildirim türü başına push'u açıp kapatma (US-38).

projectId yoksa bu ekran "Push is not set up for this build yet." der. Expo Go'da
ya da simülatörde ise push'un kurulu uygulamada çalıştığını söyler.

## Geliştirici kontrolleri

`mobile/` içinde:

| Komut | Kontrol |
|---|---|
| `npm test` | Sekme geçişlerini, kayıt, oturum geri yükleme ve profil düzenlemeyi; sahte bir backend'e karşı yoklama, puanlama, no-show itirazı, güven rozetleri ve engellemeyi doğrular. |
| `npm run lint` | Expo ESLint kuralları |
| `npm run typecheck` | TypeScript tip kontrolü |
| `npx expo-doctor` | Expo SDK ve bağımlılık uyumluluğu |

`src/app/_layout.tsx` kök yığını, `src/app/(tabs)/_layout.tsx` alt sekmeleri
tanımlar; `activity/[id].tsx` ve `users/[id].tsx` sekmelerin üzerine açılır.
Backend istekleri `src/api/`, oturum durumu `src/auth/` içindedir.
Ortak bileşenler `src/components/`, testler `tests/` altında tutulur.
