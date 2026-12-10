import { useLocalSearchParams } from 'expo-router';
import { getListing } from '../../api/endpoints';
import { useAuth } from '../../auth/AuthProvider';
import { AfterActivity } from '../../components/AfterActivity';
import { LoginForm } from '../../components/LoginForm';
import { Person } from '../../components/Person';
import { Alert, Body, Heading, Loading, Screen, Section } from '../../components/ui';
import { useLoad } from '../../components/useLoad';
import { formatDateTime } from '../../format';

/** Etkinlik özeti ve bittikten sonra yoklama, puanlama, itiraz (US-24, US-39, US-45). */
export default function ActivityScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { user } = useAuth();
  if (!user) {
    return (
      <Screen>
        <LoginForm />
      </Screen>
    );
  }
  // Oturum değişince izleyicinin rolü değişir; `key` ile baştan yüklenir.
  return <Activity key={user.id} id={id} />;
}

function Activity({ id }: { id: string }) {
  const listing = useLoad(id, () => getListing(id));

  if (!listing.value) {
    return (
      <Screen>
        <Loading label="Loading activity…" />
      </Screen>
    );
  }
  if (listing.value.kind === 'error') {
    return (
      <Screen>
        <Alert>{listing.value.message}</Alert>
      </Screen>
    );
  }

  const data = listing.value.data;
  return (
    <Screen>
      <Heading>{data.title}</Heading>
      <Body muted>
        {`${data.category.name} · ${formatDateTime(data.startTime)} · ${data.publicArea.district}, ${data.publicArea.city}`}
      </Body>
      <Section title="Organizer">
        <Person user={data.organizer} />
      </Section>
      <AfterActivity listing={data} />
    </Screen>
  );
}
