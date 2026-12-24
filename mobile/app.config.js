// Dinamik Expo yapılandırması (#37). Temel ayarlar app.json'da kalır; burada yalnızca
// Git'e girmemesi gereken dosya ve anahtarlar ortam değişkenlerinden eklenir.
//
// - GOOGLE_SERVICES_JSON: EAS'te "file" türünde ortam değişkeni. EAS build sırasında
//   google-services.json dosyasının yolunu verir. Yerelde ./google-services.json varsa o kullanılır.
// - GOOGLE_MAPS_API_KEY: Maps SDK for Android anahtarı (paket adı ve SHA-1 ile kısıtlı).
//   Tanımlı değilse Android native build'de harita açılmaz; Expo Go etkilenmez.
// - Release build'de R8 küçültmesi kapalı: SDK 58 şablonu android.enableMinifyInReleaseBuilds=true
//   açıyor ve R8, WorkManager'ın Room veritabanını (WorkDatabase) bozuyor. Preview APK açılışta
//   "Failed to create an instance of class androidx.work.impl.WorkDatabase" ile çöküyordu.
const fs = require('fs');
const path = require('path');
const { withGradleProperties } = require('expo/config-plugins');

const MINIFY_KEY = 'android.enableMinifyInReleaseBuilds';

function withReleaseMinifyDisabled(config) {
  return withGradleProperties(config, (mod) => {
    mod.modResults = mod.modResults.filter((item) => !(item.type === 'property' && item.key === MINIFY_KEY));
    mod.modResults.push({ type: 'property', key: MINIFY_KEY, value: 'false' });
    return mod;
  });
}

module.exports = ({ config }) => {
  const projectRoot = config._internal?.projectRoot ?? process.cwd();
  const localGoogleServices = path.join(projectRoot, 'google-services.json');
  const googleServicesFile =
    process.env.GOOGLE_SERVICES_JSON ||
    (fs.existsSync(localGoogleServices) ? './google-services.json' : undefined);

  const mapsKey = process.env.GOOGLE_MAPS_API_KEY;
  const plugins = [...(config.plugins ?? [])];
  if (mapsKey) {
    plugins.push(['react-native-maps', { androidGoogleMapsApiKey: mapsKey }]);
  }
  plugins.push(withReleaseMinifyDisabled);

  return {
    ...config,
    plugins,
    android: {
      ...config.android,
      ...(googleServicesFile ? { googleServicesFile } : {}),
    },
  };
};
