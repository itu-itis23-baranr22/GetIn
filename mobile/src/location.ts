import * as Location from 'expo-location';
import { Alert, Linking } from 'react-native';
import type { Point } from './discover';

type Button = { label: string; value: boolean };

/** Yerel uyarı penceresi; seçilen düğmenin değerini döner. Dışına dokunup kapatmak "hayır"dır. */
function ask(title: string, message: string, buttons: Button[]): Promise<boolean> {
  return new Promise((resolve) => {
    Alert.alert(
      title,
      message,
      buttons.map(({ label, value }) => ({
        text: label, style: value ? 'default' : 'cancel', onPress: () => resolve(value),
      })),
      { cancelable: true, onDismiss: () => resolve(false) },
    );
  });
}

const NOT_NOW: Button = { label: 'Not now', value: false };

async function offerSettings(title: string, message: string) {
  if (await ask(title, message, [NOT_NOW, { label: 'Open settings', value: true }])) {
    await Linking.openSettings();
  }
}

/** Konum izni (NFR-05.2): önce neden istendiği anlatılır, sonra telefonun izin penceresi açılır. */
async function allowed(purpose: string): Promise<boolean> {
  const current = await Location.getForegroundPermissionsAsync();
  if (current.status === 'granted') return true;
  if (!current.canAskAgain) {
    // Telefon izin penceresini bir daha açmaz; yalnızca ayarlardan verilebilir.
    await offerSettings(
      'Location is off for GetIn',
      'Allow location for GetIn in the phone settings, or long-press the map to choose a place.',
    );
    return false;
  }
  const agreed = await ask(
    'Use your location?',
    `${purpose} You can also long-press the map to choose a place.`,
    [NOT_NOW, { label: 'Continue', value: true }],
  );
  if (!agreed) return false;
  return (await Location.requestForegroundPermissionsAsync()).status === 'granted';
}

/**
 * "Use my location" (US-17, US-09): gerekirse uyarı pencereleriyle izin alıp konumu okur. Kullanıcı
 * istemezse ya da konum alınamazsa null döner; ekran haritadan seçmeyi önerir (US-17-S2).
 */
export async function askForLocation(purpose: string, accuracy: Location.Accuracy): Promise<Point | null> {
  try {
    if (!(await allowed(purpose))) return null;
    if (!(await Location.hasServicesEnabledAsync())) {
      await ask('Location is turned off', 'Turn on location on your phone, then try again.', [{ label: 'OK', value: true }]);
      return null;
    }
    const { coords } = await Location.getCurrentPositionAsync({ accuracy });
    return { lat: coords.latitude, lng: coords.longitude };
  } catch {
    await ask('Location not found', 'We could not get your location. Try again in a moment.', [{ label: 'OK', value: true }]);
    return null;
  }
}
