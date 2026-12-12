import { Link } from 'expo-router';
import { Pressable, StyleSheet, Text } from 'react-native';
import { getMyCompletedListings, getMyParticipations } from '../../api/endpoints';
import { useAuth } from '../../auth/AuthProvider';
import { PlaceholderScreen } from '../../components/PlaceholderScreen';
import { Alert, Body, Button, Heading, Loading, Screen, Section } from '../../components/ui';
import { useLoad } from '../../components/useLoad';
import { formatDateTime } from '../../format';
import { theme } from '../../theme';

type PastActivity = { id: string; title: string; startTime: string; role: 'organizer' | 'participant' };

/** Düzenlediğim ve onaylı katıldığım, tamamlanmış etkinlikler; en yenisi önce. */
async function loadPastActivities(): Promise<PastActivity[]> {
  const [organized, joined] = await Promise.all([getMyCompletedListings(), getMyParticipations()]);
  const items = new Map<string, PastActivity>();
  for (const listing of organized.items) {
    items.set(listing.id, { id: listing.id, title: listing.title, startTime: listing.startTime, role: 'organizer' });
  }
  for (const { listing } of joined.items) {
    if (listing.status === 'completed' && !items.has(listing.id)) {
      items.set(listing.id, { id: listing.id, title: listing.title, startTime: listing.startTime, role: 'participant' });
    }
  }
  return [...items.values()].sort((a, b) => Date.parse(b.startTime) - Date.parse(a.startTime));
}

function PastActivities({ userId }: { userId: string }) {
  const past = useLoad(userId, loadPastActivities);

  if (!past.value) return <Loading label="Loading your activities…" />;
  if (past.value.kind === 'error') {
    return (
      <>
        <Alert>{past.value.message}</Alert>
        <Button variant="outline" label="Try again" onPress={past.reload} />
      </>
    );
  }
  const items = past.value.data;
  return (
    <Section title="Finished activities">
      <Body muted>Mark attendance and rate the other attendees after an activity ends.</Body>
      {items.length === 0 ? (
        <Body muted>You have no finished activities yet.</Body>
      ) : (
        items.map((item) => (
          <Link key={item.id} href={{ pathname: '/activity/[id]', params: { id: item.id } }} asChild>
            <Pressable accessibilityRole="link" style={styles.item}
              accessibilityLabel={`${item.title}, ${item.role === 'organizer' ? 'you organized' : 'you joined'}`}>
              <Text style={styles.title}>{item.title}</Text>
              <Text style={styles.meta}>
                {`${formatDateTime(item.startTime)} · ${item.role === 'organizer' ? 'You organized' : 'You joined'}`}
              </Text>
            </Pressable>
          </Link>
        ))
      )}
    </Section>
  );
}

export default function MyActivities() {
  const { user } = useAuth();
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
      <PastActivities userId={user.id} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  item: { gap: 2, paddingVertical: 10, borderTopWidth: 1, borderTopColor: theme.colors.border },
  title: { color: theme.colors.foreground, fontSize: 16, fontWeight: '600' },
  meta: { color: theme.colors.muted, fontSize: theme.typography.label },
});
