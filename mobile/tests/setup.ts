/* eslint-disable @typescript-eslint/no-require-imports */
// Jest'te native modülü olmayan paketler. Router tüm rotaları yüklediği için her test dosyasında gerekir.
// jest.mock fabrikası dış kapsamdaki adlara (tipler dahil) erişemez; bu yüzden require ve tipsiz props.

jest.mock('react-native-maps', () => {
  const React = require('react');
  const { Pressable, Text, View } = require('react-native');
  const MapView = (props: { children?: unknown; accessibilityLabel?: string; onLongPress?: (event: unknown) => void }) =>
    React.createElement(Pressable, {
      accessibilityLabel: props.accessibilityLabel,
      // Uzun basış testte sabit bir noktayı seçer.
      onLongPress: () => props.onLongPress?.({ nativeEvent: { coordinate: { latitude: 41.1, longitude: 29.1 } } }),
    }, React.createElement(View, null, props.children));
  const Marker = (props: { title?: string; onPress?: () => void }) =>
    React.createElement(Pressable, { accessibilityRole: 'button', accessibilityLabel: `Pin: ${props.title}`, onPress: props.onPress },
      React.createElement(Text, null, props.title));
  return { __esModule: true, default: MapView, Marker };
});

jest.mock('expo-location', () => ({
  Accuracy: { Balanced: 3, High: 4 },
  // Varsayılan: izin zaten verilmiş, uyarı penceresi açılmaz (bkz. location.test.tsx).
  getForegroundPermissionsAsync: jest.fn(async () => ({ status: 'granted', canAskAgain: true })),
  hasServicesEnabledAsync: jest.fn(async () => true),
  requestForegroundPermissionsAsync: jest.fn(async () => ({ status: 'granted' })),
  getCurrentPositionAsync: jest.fn(async () => ({ coords: { latitude: 41.0151, longitude: 28.9795 } })),
}));

// Push (#42): testlerde simülatör gibi davranır; push testleri bu mock'ları kendisi değiştirir.
jest.mock('expo-device', () => ({ isDevice: false }));

jest.mock('expo-notifications', () => {
  // Düz fonksiyon: jest.resetAllMocks kullanan dosyalarda da abonelik nesnesi döner.
  const responseListeners: ((response: unknown) => void)[] = [];
  return {
    __responseListeners: responseListeners,
    addNotificationResponseReceivedListener: (listener: (response: unknown) => void) => {
      responseListeners.push(listener);
      return { remove: () => responseListeners.splice(responseListeners.indexOf(listener), 1) };
    },
    AndroidImportance: { DEFAULT: 3 },
    setNotificationHandler: jest.fn(),
    setNotificationChannelAsync: jest.fn(async () => null),
    getPermissionsAsync: jest.fn(async () => ({ granted: true, canAskAgain: true, status: 'granted' })),
    requestPermissionsAsync: jest.fn(async () => ({ granted: true, canAskAgain: true, status: 'granted' })),
    getExpoPushTokenAsync: jest.fn(async () => ({ type: 'expo', data: 'ExponentPushToken[test-device]' })),
  };
});

jest.mock('expo-file-system', () => ({
  File: class {
    uri;
    constructor(path: string) {
      this.uri = path;
    }
    // Testteki FormData (Node) dosya yerine metin saklar.
    toString() {
      return this.uri;
    }
  },
}));

// Profil fotoğrafı: galeri, kamera ve küçültme native modüllerdir; varsayılan olarak bir fotoğraf seçilir.
jest.mock('expo-image-picker', () => ({
  requestCameraPermissionsAsync: jest.fn(async () => ({ granted: true, canAskAgain: true })),
  launchCameraAsync: jest.fn(async () => ({ canceled: false, assets: [{ uri: 'file:///camera.jpg', width: 1200, height: 1200 }] })),
  launchImageLibraryAsync: jest.fn(async () => ({ canceled: false, assets: [{ uri: 'file:///photo.jpg', width: 1200, height: 1200 }] })),
}));

jest.mock('expo-image-manipulator', () => {
  const context: Record<string, jest.Mock> = {
    crop: jest.fn(() => context),
    resize: jest.fn(() => context),
    renderAsync: jest.fn(async () => ({ saveAsync: async () => ({ uri: 'file:///small.jpg', width: 512, height: 512 }) })),
  };
  return { __context: context, SaveFormat: { JPEG: 'jpeg' }, ImageManipulator: { manipulate: jest.fn(() => context) } };
});
