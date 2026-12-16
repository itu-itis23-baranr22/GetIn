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

### Push bildirimleri

Expo Go, SDK 53'ten beri Android'de push desteklemiyor. Push'u denemek için
Android development build gerekiyor:

1. `npx eas init` ile EAS projesi oluştur. Komut `app.json`'a
   `extra.eas.projectId` ekler.
2. Firebase projesindeki `google-services.json` dosyasını EAS'e yükle. Bu,
   FCM kimlik bilgisi içindir.
3. `npx eas build --profile development --platform android` ile build al.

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
