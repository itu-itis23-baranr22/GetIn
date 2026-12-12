import { useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { errorMessage } from '../../api/client';
import { getNotifications, markAllNotificationsRead, markNotificationRead } from '../../api/endpoints';
import type { AppNotification } from '../../api/types';
import { useAuth } from '../../auth/AuthProvider';
import { PlaceholderScreen } from '../../components/PlaceholderScreen';
import { Alert, Body, Button, Heading, Loading, Screen, Section } from '../../components/ui';
import { useLoad } from '../../components/useLoad';
import { useRefreshOnFocus } from '../../components/useRefreshOnFocus';
import { formatDateTime } from '../../format';
import { theme } from '../../theme';

/** Uygulama içi bildirimler (US-22): okunmamışlar işaretli; dokununca okunur ve ilgili etkinlik açılır. */
function NotificationList({ userId }: { userId: string }) {
  const router = useRouter();
  const page = useLoad(userId, getNotifications);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  useRefreshOnFocus(page.reload);

  if (!page.value) return <Loading label="Loading notifications…" />;
  if (page.value.kind === 'error') {
    return (
      <>
        <Alert>{page.value.message}</Alert>
        <Button variant="outline" label="Try again" onPress={page.reload} />
      </>
    );
  }
  const data = page.value.data;

  function markLocally(ids: string[] | 'all') {
    const now = new Date().toISOString();
    const items = data.items.map((item) =>
      (ids === 'all' || ids.includes(item.id)) && !item.readAt ? { ...item, readAt: now } : item);
    const unreadCount = ids === 'all' ? 0 : Math.max(0, data.unreadCount - ids.filter((nid) =>
      data.items.some((item) => item.id === nid && !item.readAt)).length);
    page.set({ kind: 'ok', data: { ...data, items, unreadCount } });
  }

  async function open(item: AppNotification) {
    setError(null);
    if (!item.readAt) {
      markLocally([item.id]);
      // Okundu bilgisi gitmezse liste yenilenince düzelir; gezinmeyi engellemesin.
      markNotificationRead(item.id).catch(() => undefined);
    }
    if (item.target.listingId) {
      router.push({ pathname: '/activity/[id]', params: { id: item.target.listingId } });
    }
  }

  async function markAll() {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      await markAllNotificationsRead();
      markLocally('all');
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      {error && <Alert>{error}</Alert>}
      <Section title={data.unreadCount > 0 ? `${data.unreadCount} unread` : 'All read'}>
        {data.items.length === 0 ? (
          <Body muted>Updates about your activities will appear here.</Body>
        ) : data.items.map((item) => (
          <Pressable key={item.id} accessibilityRole="button" onPress={() => open(item)}
            accessibilityLabel={`${item.readAt ? '' : 'Unread: '}${item.title}`} style={styles.item}>
            <View style={styles.titleRow}>
              {!item.readAt && <View style={styles.dot} />}
              <Text style={[styles.title, !item.readAt && styles.unread]}>{item.title}</Text>
            </View>
            <Text style={styles.body}>{item.body}</Text>
            <Text style={styles.meta}>{formatDateTime(item.createdAt)}</Text>
          </Pressable>
        ))}
      </Section>
      {data.unreadCount > 0 && (
        <Button variant="outline" label={busy ? 'Marking…' : 'Mark all as read'} disabled={busy} onPress={markAll} />
      )}
    </>
  );
}

export default function Notifications() {
  const { user } = useAuth();
  const router = useRouter();
  if (!user) {
    return (
      <PlaceholderScreen
        title="Notifications"
        description="Sign in on the Profile tab to see updates about your activities."
      />
    );
  }
  return (
    <Screen>
      <Heading>Notifications</Heading>
      <Button variant="ghost" label="Notification settings" onPress={() => router.push('/notification-settings')} />
      <NotificationList userId={user.id} />
    </Screen>
  );
}

const { colors, typography } = theme;
const styles = StyleSheet.create({
  item: { gap: 4, paddingVertical: 10, borderTopWidth: 1, borderTopColor: colors.border },
  titleRow: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  dot: { width: 8, height: 8, borderRadius: 4, backgroundColor: colors.accent },
  title: { color: colors.foreground, fontSize: 16, flexShrink: 1 },
  unread: { fontWeight: '700' },
  body: { color: colors.foreground, fontSize: 15, lineHeight: 21 },
  meta: { color: colors.muted, fontSize: typography.label },
});
