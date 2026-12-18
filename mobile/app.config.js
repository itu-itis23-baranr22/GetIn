// Dinamik Expo yapılandırması (#37). Temel ayarlar app.json'da kalır; burada yalnızca
// Git'e girmemesi gereken dosya ve anahtarlar ortam değişkenlerinden eklenir.
//
// - GOOGLE_SERVICES_JSON: EAS'te "file" türünde ortam değişkeni. EAS build sırasında
//   google-services.json dosyasının yolunu verir. Yerelde ./google-services.json varsa o kullanılır.
// - GOOGLE_MAPS_API_KEY: Maps SDK for Android anahtarı (paket adı ve SHA-1 ile kısıtlı).
//   Tanımlı değilse Android native build'de harita açılmaz; Expo Go etkilenmez.
const fs = require('fs');
const path = require('path');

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

  return {
    ...config,
    plugins,
    android: {
      ...config.android,
      ...(googleServicesFile ? { googleServicesFile } : {}),
    },
  };
};
