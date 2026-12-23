import Constants from 'expo-constants';
import * as Device from 'expo-device';
import * as Notifications from 'expo-notifications';
import { AndroidImportance } from 'expo-notifications';
import { Platform } from 'react-native';
import { deletePushToken, registerPushToken } from './api/endpoints';

/**
 * Push bildirimleri (FR-27, US-38). Backend Expo push servisini kullanır; bu yüzden cihazın Expo
 * push token'ı `POST /users/me/push-tokens` ile kaydedilir. Push yalnızca development build ya da
 * mağaza sürümünde çalışır (Expo Go SDK 53'ten beri Android'de push desteklemez) ve EAS proje
 * kimliği (`extra.eas.projectId`) gerekir.
 */

export type PushSetup = 'registered' | 'denied' | 'unsupported' | 'unconfigured';

let registeredToken: string | null = null;

// Uygulama açıkken gelen bildirim de banner olarak görünsün.
Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowBanner: true,
    shouldShowList: true,
    shouldPlaySound: false,
    shouldSetBadge: false,
  }),
});

function projectId(): string | undefined {
  const extra = Constants.expoConfig?.extra as { eas?: { projectId?: string } } | undefined;
  return extra?.eas?.projectId ?? Constants.easConfig?.projectId;
}

/** İzin ister, token'ı alır ve oturumdaki kullanıcıya kaydeder. */
export async function registerForPush(): Promise<PushSetup> {
  if (!Device.isDevice || (Platform.OS !== 'android' && Platform.OS !== 'ios')) return 'unsupported';
  if (Platform.OS === 'android') {
    await Notifications.setNotificationChannelAsync('default', {
      name: 'GetIn',
      importance: AndroidImportance.DEFAULT,
    });
  }
  let permission = await Notifications.getPermissionsAsync();
  if (!permission.granted && permission.canAskAgain) permission = await Notifications.requestPermissionsAsync();
  if (!permission.granted) return 'denied';
  const id = projectId();
  if (!id) return 'unconfigured';
  const { data: token } = await Notifications.getExpoPushTokenAsync({ projectId: id });
  await registerPushToken(token, Platform.OS);
  registeredToken = token;
  return 'registered';
}

/**
 * Çıkışta bu cihazın token'ını siler; çıkış yapan hesaba push gitmesin. İstek eşzamanlı başlar,
 * böylece oturum temizlenmeden önceki yetki kullanılır.
 */
export function forgetPushToken(): Promise<void> {
  const token = registeredToken;
  registeredToken = null;
  return token ? deletePushToken(token) : Promise.resolve();
}

/** Bildirime dokunulunca açılacak ekran; backend `data.screen` gönderir. */
export function screenFor(response: Notifications.NotificationResponse): string | null {
  const data = response.notification.request.content.data as { screen?: unknown } | undefined;
  return data?.screen === 'notifications' ? '/notifications' : null;
}

/** Hesap silinince yalnızca yerel kaydı unutur; sunucu cihaz token'larını hesapla birlikte siler (FR-06.1). */
export function discardPushToken(): void {
  registeredToken = null;
}
