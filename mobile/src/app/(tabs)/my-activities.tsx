import { Link, useRouter } from 'expo-router';
import { Pressable, StyleSheet, Text } from 'react-native';
import { getMyJoinRequests, getMyListings } from '../../api/endpoints';
import type { JoinRequestStatus, ListingStatus } from '../../api/types';
import { useAuth } from '../../auth/AuthProvider';
import { PlaceholderScreen } from '../../components/PlaceholderScreen';
import { Alert, Body, Button, Heading, Loading, Screen, Section } from '../../components/ui';
import { useLoad } from '../../components/useLoad';
import { useRefreshOnFocus } from '../../components/useRefreshOnFocus';
import { formatDateTime } from '../../format';
import { ACTIVE_STATUSES, STATUS_LABEL } from '../../participation';
import { theme } from '../../theme';

type Item = { id: string; title: string; startTime: string; note: string };

const UPCOMING: ListingStatus[] = ['under_review', 'open', 'full', 'started'];
const LISTING_LABEL: Partial<Record<ListingStatus, string>> = {
  under_review: 'You organize · under review',
  full: 'You organize · full',
  started: 'You organize · started',
};

/** Yaklaşan (düzenlediğim ve isteklerim) ve tamamlanmış etkinlikler. */
async function loadActivities(): Promise<{ upcoming: Item[]; finished: Item[] }> {
  const [organized, upcomingRequests, past] = await Promise.all([
    getMyListings(),
    getMyJoinRequests({ statuses: ACTIVE_STATUSES, upcomingOnly: true }),
    getMyJoinRequests({ statuses: ['approved'], upcomingOnly: false }),
  ]);
  const upcoming = new Map<string, Item>();
  const finished = new Map<string, Item>();
  for (const listing of organized.items) {
    const item = { id: listing.id, title: listing.title, startTime: listing.startTime };
    if (listing.status === 'completed') finished.set(listing.id, { ...item, note: 'You organized' });
    else if (UPCOMING.includes(listing.status)) {
      upcoming.set(listing.id, { ...item, note: LISTING_LABEL[listing.status] ?? 'You organize' });
    }
  }
  for (const request of upcomingRequests.items) {
    const { listing } = request;
    if (!upcoming.has(listing.id) && listing.status !== 'cancelled') {
      upcoming.set(listing.id, {
        id: listing.id, title: listing.title, startTime: listing.startTime,
        note: STATUS_LABEL[request.status as JoinRequestStatus],
      });
    }
  }
  for (const { listing } of past.items) {
    if (listing.status === 'completed' && !finished.has(listing.id)) {
      finished.set(listing.id, { id: listing.id, title: listing.title, startTime: listing.startTime, note: 'You joined' });
    }
  }
  const byStart = (a: Item, b: Item) => Date.parse(a.startTime) - Date.parse(b.startTime);
  return {
    upcoming: [...upcoming.values()].sort(byStart),
    finished: [...finished.values()].sort((a, b) => byStart(b, a)),
  };
}

function ActivityLink({ item }: { item: Item }) {
  return (
    <Link href={{ pathname: '/activity/[id]', params: { id: item.id } }} asChild>
      <Pressable accessibilityRole="link" accessibilityLabel={`${item.title}, ${item.note}`} style={styles.item}>
        <Text style={styles.title}>{item.title}</Text>
        <Text style={styles.meta}>{`${formatDateTime(item.startTime)} · ${item.note}`}</Text>
      </Pressable>
    </Link>
  );
}

function Activities({ userId }: { userId: string }) {
  const activities = useLoad(userId, loadActivities);
  useRefreshOnFocus(activities.reload);

  if (!activities.value) return <Loading label="Loading your activities…" />;
  if (activities.value.kind === 'error') {
    return (
      <>
        <Alert>{activities.value.message}</Alert>
        <Button variant="outline" label="Try again" onPress={activities.reload} />
      </>
    );
  }
  const { upcoming, finished } = activities.value.data;
  return (
    <>
      <Section title="Upcoming">
        {upcoming.length === 0
          ? <Body muted>Activities you organize, join or request to join will appear here.</Body>
          : upcoming.map((item) => <ActivityLink key={item.id} item={item} />)}
      </Section>
      <Section title="Finished activities">
        <Body muted>Mark attendance and rate the other attendees after an activity ends.</Body>
        {finished.length === 0
          ? <Body muted>You have no finished activities yet.</Body>
          : finished.map((item) => <ActivityLink key={item.id} item={item} />)}
      </Section>
      <Button variant="outline" label="Refresh" onPress={activities.reload} />
    </>
  );
}

export default function MyActivities() {
  const { user } = useAuth();
  const router = useRouter();
  if (!user) {
    return (
      <PlaceholderScreen
        title="My Activities"
        description="Sign in on the Profile tab to see the activities you organize or join."
      />
    );
  }
  return (
    <Screen>
      <Heading>My Activities</Heading>
      <Button label="Create an activity" onPress={() => router.push('/listings/new')} />
      <Activities userId={user.id} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  item: { gap: 2, paddingVertical: 10, borderTopWidth: 1, borderTopColor: theme.colors.border },
  title: { color: theme.colors.foreground, fontSize: 16, fontWeight: '600' },
  meta: { color: theme.colors.muted, fontSize: theme.typography.label },
});
