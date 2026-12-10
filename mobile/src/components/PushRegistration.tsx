import * as Notifications from 'expo-notifications';
import { useRouter, type Href } from 'expo-router';
import { useEffect } from 'react';
import { useAuth } from '../auth/AuthProvider';
import { registerForPush, screenFor } from '../push';

/**
 * Oturum açılınca bu cihazı push için kaydeder; bildirime dokunulunca ilgili ekranı açar.
 * Kayıt başarısız olursa sessizce geçilir: ayarlar ekranından yeniden denenebilir.
 */
export function PushRegistration() {
  const { user } = useAuth();
  const router = useRouter();
  const userId = user?.id ?? null;

  useEffect(() => {
    if (!userId) return;
    registerForPush().catch(() => undefined);
  }, [userId]);

  useEffect(() => {
    const subscription = Notifications.addNotificationResponseReceivedListener((response) => {
      const screen = screenFor(response);
      if (screen) router.push(screen as Href);
    });
    return () => subscription.remove();
  }, [router]);

  return null;
}
