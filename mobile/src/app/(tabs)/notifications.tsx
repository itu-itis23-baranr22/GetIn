import { useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { errorMessage } from '../../api/client';
import {
  getNotifications,
  markAllNotificationsRead,
  markNotificationRead,
  NOTIFICATION_GROUPS,
} from '../../api/endpoints';
import type { AppNotification, NotificationGroup, NotificationPage } from '../../api/types';
import { useAuth } from '../../auth/AuthProvider';
import { PlaceholderScreen } from '../../components/PlaceholderScreen';
import { Alert, Body, Button, Heading, Loading, Screen, Section } from '../../components/ui';
import { useLoad } from '../../components/useLoad';
import { useRefreshOnFocus } from '../../components/useRefreshOnFocus';
import { formatDateTime } from '../../format';
import { theme } from '../../theme';

const TABS: { value: NotificationGroup | null; label: string }[] = [
  { value: null, label: 'All' },
  ...NOTIFICATION_GROUPS,
];

function emptyText(group: NotificationGroup | null): string {
  const label = NOTIFICATION_GROUPS.find((item) => item.value === group)?.label;
  return label ? `No notifications in ${label} yet.` : 'Updates about your activities will appear here.';
}

function zeroByGroup(): Record<NotificationGroup, number> {
  return { requests: 0, activities: 0, messages: 0, ratings: 0, account: 0 };
}

/**
 * Uygulama içi bildirimler (US-22, #165): türlere göre gruplu sekme çubuğu, grup başına okunmamış
 * sayıları; dokununca okunur ve ilgili etkinlik açılır.
 */
function NotificationList({ userId }: { userId: string }) {
  const router = useRouter();
  const [group, setGroup] = useState<NotificationGroup | null>(null);
  const page = useLoad(`${userId}|${group ?? 'all'}`, () => getNotifications(group ?? undefined));
  const [lastCounts, setLastCounts] = useState<Pick<NotificationPage, 'unreadCount' | 'unreadByGroup'> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  useRefreshOnFocus(page.reload);

  const loaded = page.value?.kind === 'ok' ? page.value.data : null;
  const counts = loaded ?? lastCounts;
  if (loaded && (lastCounts?.unreadCount !== loaded.unreadCount || lastCounts?.unreadByGroup !== loaded.unreadByGroup)) {
    setLastCounts({ unreadCount: loaded.unreadCount, unreadByGroup: loaded.unreadByGroup });
  }

  function badge(tab: NotificationGroup | null): number {
    if (!counts) return 0;
    return tab === null ? counts.unreadCount : (counts.unreadByGroup?.[tab] ?? 0);
  }

  function markLocally(data: NotificationPage, ids: string[] | 'all') {
    const now = new Date().toISOString();
    const newlyRead = data.items.filter((item) => (ids === 'all' || ids.includes(item.id)) && !item.readAt);
    const items = data.items.map((item) =>
      (ids === 'all' || ids.includes(item.id)) && !item.readAt ? { ...item, readAt: now } : item);
    const unreadCount = ids === 'all' ? 0 : Math.max(0, data.unreadCount - newlyRead.length);
    let unreadByGroup = data.unreadByGroup;
    if (ids === 'all') {
      unreadByGroup = zeroByGroup();
    } else if (unreadByGroup) {
      const next = { ...unreadByGroup };
      for (const item of newlyRead) {
        next[item.group] = Math.max(0, (next[item.group] ?? 0) - 1);
      }
      unreadByGroup = next;
    }
    const nextData: NotificationPage = { ...data, items, unreadCount, unreadByGroup };
    page.set({ kind: 'ok', data: nextData });
    setLastCounts({ unreadCount, unreadByGroup });
  }

  async function open(data: NotificationPage, item: AppNotification) {
    setError(null);
    if (!item.readAt) {
      markLocally(data, [item.id]);
      // Okundu bilgisi gitmezse liste yenilenince düzelir; gezinmeyi engellemesin.
      markNotificationRead(item.id).catch(() => undefined);
    }
    if (item.target.listingId) {
      router.push({ pathname: '/activity/[id]', params: { id: item.target.listingId } });
    }
  }

  async function markAll(data: NotificationPage) {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      await markAllNotificationsRead();
      markLocally(data, 'all');
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  const totalUnread = counts?.unreadCount ?? 0;

  return (
    <>
      <ScrollView
        horizontal
        showsHorizontalScrollIndicator={false}
        accessibilityLabel="Notification groups"
        contentContainerStyle={styles.tabs}
      >
        {TABS.map((tab) => {
          const selected = group === tab.value;
          const count = badge(tab.value);
          return (
            <Button
              key={tab.label}
              variant={selected ? 'primary' : 'outline'}
              selected={selected}
              label={count > 0 ? `${tab.label} (${count})` : tab.label}
              accessibilityLabel={count > 0 ? `${tab.label}, ${count} unread` : tab.label}
              onPress={() => {
                setGroup(tab.value);
                setError(null);
              }}
              style={styles.tab}
            />
          );
        })}
      </ScrollView>

      {error && <Alert>{error}</Alert>}

      {!page.value ? (
        <Loading label="Loading notifications…" />
      ) : page.value.kind === 'error' ? (
        <>
          <Alert>{page.value.message}</Alert>
          <Button variant="outline" label="Try again" onPress={page.reload} />
        </>
      ) : (
        <>
          <Section title={totalUnread > 0 ? `${totalUnread} unread` : 'All read'}>
            {page.value.data.items.length === 0 ? (
              <Body muted>{emptyText(group)}</Body>
            ) : page.value.data.items.map((item) => (
              <Pressable key={item.id} accessibilityRole="button" onPress={() => open(loaded!, item)}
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
          {totalUnread > 0 && (
            <Button variant="outline" label={busy ? 'Marking…' : 'Mark all as read'} disabled={busy}
              onPress={() => markAll(loaded!)} />
          )}
        </>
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

const { colors, spacing, typography } = theme;
const styles = StyleSheet.create({
  tabs: { flexDirection: 'row', gap: spacing.small, paddingVertical: 2 },
  tab: { minHeight: 36, paddingHorizontal: 12 },
  item: { gap: 4, paddingVertical: 10, borderTopWidth: 1, borderTopColor: colors.border },
  titleRow: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  dot: { width: 8, height: 8, borderRadius: 4, backgroundColor: colors.accent },
  title: { color: colors.foreground, fontSize: 16, flexShrink: 1 },
  unread: { fontWeight: '700' },
  body: { color: colors.foreground, fontSize: 15, lineHeight: 21 },
  meta: { color: colors.muted, fontSize: typography.label },
});
