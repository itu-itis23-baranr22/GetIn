import { useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { errorMessage } from '../../api/client';
import { getNotifications, markAllNotificationsRead, markNotificationRead } from '../../api/endpoints';
import type { AppNotification, NotificationGroup } from '../../api/types';
import { useAuth } from '../../auth/AuthProvider';
import { PlaceholderScreen } from '../../components/PlaceholderScreen';
import { Alert, Body, Button, Heading, Loading, Screen, Section } from '../../components/ui';
import { useLoad } from '../../components/useLoad';
import { useRefreshOnFocus } from '../../components/useRefreshOnFocus';
import { formatDateTime } from '../../format';
import { theme } from '../../theme';

type Tab = 'all' | NotificationGroup;

const TABS: { value: Tab; label: string; empty: string }[] = [
  { value: 'all', label: 'All', empty: 'Updates about your activities will appear here.' },
  { value: 'messages', label: 'Messages', empty: 'No message notifications yet.' },
  { value: 'requests', label: 'Requests', empty: 'No join or membership requests yet.' },
  { value: 'activities', label: 'Activities', empty: 'No activity updates yet.' },
  { value: 'ratings', label: 'Ratings', empty: 'No rating or attendance notices yet.' },
  { value: 'account', label: 'Account', empty: 'No account or moderation notices yet.' },
];

type Unread = Partial<Record<Tab, number>>;

/** Mesajlar, istekler, etkinlik ve hesap bildirimleri için sekmeler; yanında okunmamış sayısı. */
function NotificationTabs({ tab, unread, onChange }: { tab: Tab; unread: Unread; onChange: (tab: Tab) => void }) {
  return (
    <ScrollView horizontal showsHorizontalScrollIndicator={false} accessibilityRole="tablist" contentContainerStyle={styles.tabs}>
      {TABS.map(({ value, label }) => {
        const count = unread[value] ?? 0;
        const selected = tab === value;
        return (
          <Pressable key={value} accessibilityRole="tab" accessibilityState={{ selected }} onPress={() => onChange(value)}
            accessibilityLabel={count > 0 ? `${label}, ${count} unread` : label} style={[styles.tab, selected && styles.tabSelected]}>
            <Text style={[styles.tabLabel, selected && styles.tabLabelSelected]}>{label}</Text>
            {count > 0 && <Text style={styles.count}>{count}</Text>}
          </Pressable>
        );
      })}
    </ScrollView>
  );
}

/** Uygulama içi bildirimler (US-22): okunmamışlar işaretli; dokununca okunur ve ilgili etkinlik açılır. */
function NotificationList({ userId, tab, onUnread }: { userId: string; tab: Tab; onUnread: (unread: Unread) => void }) {
  const group = tab === 'all' ? undefined : tab;
  const router = useRouter();
  const page = useLoad(`${userId}|${tab}`, () => getNotifications(group));
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  useRefreshOnFocus(page.reload);

  const loaded = page.value?.kind === 'ok' ? page.value.data : null;
  useEffect(() => {
    if (loaded) onUnread({ all: loaded.unreadCount, ...loaded.unreadByGroup });
  }, [loaded, onUnread]);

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

  const unreadInTab = group ? data.unreadByGroup[group] : data.unreadCount;

  /**
   * Bir bildirimi ya da bu sekmenin tümünü (`all`) hemen okundu gösterir. "All" sekmesinde açılan tek
   * bildirimin kendi sekmesindeki sayacı, ekrana dönünce sunucudan yenilenir.
   */
  function markLocally(target: string | 'all') {
    const now = new Date().toISOString();
    const items = data.items.map((item) =>
      (target === 'all' || item.id === target) && !item.readAt ? { ...item, readAt: now } : item);
    const marked = target === 'all' ? unreadInTab : 1;
    let counts = data.unreadByGroup;
    if (group) counts = { ...counts, [group]: Math.max(0, counts[group] - marked) };
    else if (target === 'all') counts = { messages: 0, requests: 0, activities: 0, ratings: 0, account: 0 };
    page.set({
      kind: 'ok',
      data: { ...data, items, unreadCount: Math.max(0, data.unreadCount - marked), unreadByGroup: counts },
    });
  }

  async function open(item: AppNotification) {
    setError(null);
    if (!item.readAt) {
      markLocally(item.id);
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
      if (group) {
        // Sunucunun toplu işlemi bütün sekmeleri okundu yapar; burada yalnızca bu sekmedekiler.
        await Promise.all(data.items.filter((item) => !item.readAt).map((item) => markNotificationRead(item.id)));
        page.reload();
      } else {
        await markAllNotificationsRead();
        markLocally('all');
      }
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      {error && <Alert>{error}</Alert>}
      <Section title={unreadInTab > 0 ? `${unreadInTab} unread` : 'All read'}>
        {data.items.length === 0 ? (
          <Body muted>{TABS.find((item) => item.value === tab)!.empty}</Body>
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
      {unreadInTab > 0 && (
        <Button variant="outline" label={busy ? 'Marking…' : 'Mark all as read'} disabled={busy} onPress={markAll} />
      )}
    </>
  );
}

export default function Notifications() {
  const { user } = useAuth();
  const router = useRouter();
  const [tab, setTab] = useState<Tab>('all');
  const [unread, setUnread] = useState<Unread>({});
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
      <NotificationTabs tab={tab} unread={unread} onChange={setTab} />
      <NotificationList key={tab} userId={user.id} tab={tab} onUnread={setUnread} />
    </Screen>
  );
}

const { colors, typography } = theme;
const styles = StyleSheet.create({
  tabs: { gap: 8 },
  tab: {
    minHeight: 44, flexDirection: 'row', alignItems: 'center', gap: 6, paddingHorizontal: 14,
    borderRadius: 999, borderWidth: 1, borderColor: colors.border,
  },
  tabSelected: { backgroundColor: colors.accent, borderColor: colors.accent },
  tabLabel: { color: colors.foreground, fontSize: 15, fontWeight: '600' },
  tabLabelSelected: { color: colors.background },
  count: {
    minWidth: 20, paddingHorizontal: 6, borderRadius: 10, overflow: 'hidden', textAlign: 'center',
    color: colors.background, backgroundColor: colors.foreground, fontSize: 12, lineHeight: 20, fontWeight: '700',
  },
  item: { gap: 4, paddingVertical: 10, borderTopWidth: 1, borderTopColor: colors.border },
  titleRow: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  dot: { width: 8, height: 8, borderRadius: 4, backgroundColor: colors.accent },
  title: { color: colors.foreground, fontSize: 16, flexShrink: 1 },
  unread: { fontWeight: '700' },
  body: { color: colors.foreground, fontSize: 15, lineHeight: 21 },
  meta: { color: colors.muted, fontSize: typography.label },
});
