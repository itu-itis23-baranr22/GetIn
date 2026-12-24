import * as Location from 'expo-location';
import { Alert, Linking } from 'react-native';

export type LocationPurpose = 'meeting_point' | 'discover';

export type DeviceLocationResult =
  | { kind: 'ok'; point: { lat: number; lng: number } }
  | { kind: 'cancelled' }
  | { kind: 'denied' }
  | { kind: 'error' };

const EXPLANATION: Record<LocationPurpose, string> = {
  meeting_point:
    'GetIn uses your location only to set the meeting point. It is not shared with other users.',
  discover:
    'GetIn uses your location only to show activities near you. It is not shared with other users.',
};

function confirmLocationPrompt(purpose: LocationPurpose): Promise<boolean> {
  return new Promise((resolve) => {
    Alert.alert(
      'Use your location?',
      EXPLANATION[purpose],
      [
        { text: 'Not now', style: 'cancel', onPress: () => resolve(false) },
        { text: 'Continue', onPress: () => resolve(true) },
      ],
      { cancelable: true, onDismiss: () => resolve(false) },
    );
  });
}

/**
 * Konum iznini istemeden önce neden gerektiğini açıklar ve onay alır (#168; NFR-05.2).
 * "Not now" seçilirse sistem izin penceresi açılmaz; reddedilir veya okunamazsa açık uyarı gösterilir.
 */
export async function requestDeviceLocation(
  purpose: LocationPurpose,
  accuracy: Location.LocationAccuracy = Location.Accuracy.Balanced,
): Promise<DeviceLocationResult> {
  const confirmed = await confirmLocationPrompt(purpose);
  if (!confirmed) return { kind: 'cancelled' };

  try {
    const permission = await Location.requestForegroundPermissionsAsync();
    if (permission.status !== 'granted') {
      if (permission.canAskAgain === false) {
        Alert.alert(
          'Location permission denied',
          'Location access is off for GetIn. You can use the map instead, or open settings to allow location access.',
          [
            { text: 'Not now', style: 'cancel' },
            { text: 'Open settings', onPress: () => void Linking.openSettings() },
          ],
        );
      } else {
        Alert.alert(
          'Location permission denied',
          'You can still pick a place on the map instead.',
          [{ text: 'OK' }],
        );
      }
      return { kind: 'denied' };
    }

    const servicesEnabled =
      typeof Location.hasServicesEnabledAsync === 'function'
        ? await Location.hasServicesEnabledAsync()
        : true;
    if (!servicesEnabled) {
      Alert.alert(
        'Location services are off',
        'Turn on location services in your device settings, or pick a place on the map instead.',
        [{ text: 'OK' }],
      );
      return { kind: 'error' };
    }

    const position = await Location.getCurrentPositionAsync({ accuracy });
    return {
      kind: 'ok',
      point: { lat: position.coords.latitude, lng: position.coords.longitude },
    };
  } catch {
    Alert.alert(
      'Location unavailable',
      'Could not read your location right now. Check that location services are on, or pick a place on the map instead.',
      [{ text: 'OK' }],
    );
    return { kind: 'error' };
  }
}
