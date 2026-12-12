# GetIn Mobile

React Native + Expo + TypeScript mobil istemcisi (Android ve iOS).
Expo Router ile Discover, My Activities, Notifications ve Profile sekmeleri arasında
geçiş yapılır. Ekranlar şimdilik kendi bölümlerini tanıtan yer tutuculardır.

## Fiziksel cihazda çalıştırma

1. GetIn repo kökünden `cd mobile` ile mobil klasöre geç.
2. `node --version` ile takımın kullandığı Node 22.23.5 sürümünü doğrula.
   `fnm` kullanıyorsan `fnm use 22.23.5` bu sürümü seçer.
3. İlk kurulumda veya lockfile değiştiğinde `npm ci` ile bağımlılıkları yükle.
4. Telefona SDK 58 uyumlu Expo Go yükle. Mac ve telefonu aynı Wi-Fi ağına bağla.
5. `npm start -- --go` ile geliştirme sunucusunu başlat. Android'de Expo Go'dan,
   iPhone'da Kamera uygulamasından terminaldeki QR kodu okut. iPhone'da giriş
   istenirse bilgisayarda `npx expo login` ve telefonda Expo Go ile aynı hesabı kullan.
6. Discover açıldığında sırayla My Activities, Notifications, Profile ve Discover'a
   dokun. Her geçişte başlığı, açıklamayı ve etkin sekme işaretini kontrol et.
   TalkBack veya VoiceOver ile sekme adlarını ve seçili durumunu da kontrol edebilirsin.
7. Sunucuyu kapatmak için terminalde Ctrl+C kullan.

Mobil uygulama Docker Compose'a dahil değildir. Bu sürümdeki sekmeler yerel
olarak çalışır. Gelecekte fiziksel cihazdan backend API'ye bağlanırken Mac'in
yerel ağ IP adresi kullanılmalıdır.

## Geliştirici kontrolleri

`mobile/` içinde:

| Komut | Kontrol |
|---|---|
| `npm test` | Dört rotayı doğrudan açar ve sekmelere basarak geçiş yapar. Ekran başlığını, açıklamayı ve ekran okuyucuya bildirilen seçili sekmeyi doğrular. |
| `npm run lint` | Expo ESLint kuralları |
| `npm run typecheck` | TypeScript tip kontrolü |
| `npx expo-doctor` | Expo SDK ve bağımlılık uyumluluğu |

`src/app/_layout.tsx` ortak alt sekme çubuğunu tanımlar. Aynı dizindeki
`.tsx` ekran dosyaları rotalardır. Ortak ekran bileşeni `src/components/`,
renk, yazı ve boşluk değerleri `src/theme.ts` içindedir. Test dosyaları
Router'ın onları ekran olarak algılamaması için `tests/` altında tutulur.
