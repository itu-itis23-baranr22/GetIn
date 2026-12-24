import { useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { getListing } from '../../api/endpoints';
import type { ListingDetail } from '../../api/types';
import { useAuth } from '../../auth/AuthProvider';
import { AfterActivity } from '../../components/AfterActivity';
import { JoinPanel } from '../../components/JoinPanel';
import { LoginForm } from '../../components/LoginForm';
import { MessageBoard } from '../../components/MessageBoard';
import { OrganizerActions } from '../../components/OrganizerActions';
import { OrganizerPanel } from '../../components/OrganizerPanel';
import { Person } from '../../components/Person';
import { ReportButton } from '../../components/ReportButton';
import { Alert, Body, Heading, Loading, Screen, Section, Status } from '../../components/ui';
import { useLoad } from '../../components/useLoad';
import { useRefreshOnFocus } from '../../components/useRefreshOnFocus';
import { formatCost, formatDateTime, formatDuration } from '../../format';
import { minimumLabel } from '../../listing-form';

const STATUS_NOTE: Partial<Record<ListingDetail['status'], string>> = {
  under_review: 'This listing is being reviewed by the moderators.',
  started: 'This activity has started.',
  completed: 'This activity has ended.',
  cancelled: 'This activity was cancelled.',
};

/**
 * İlan detayı (US-12): bilgiler, katılım (US-18 – US-21), organizatör paneli (US-19) ve etkinlik
 * bittikten sonra yoklama, puanlama, itiraz (US-24, US-39, US-45).
 */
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
  return <Activity key={user.id} id={id} myId={user.id} />;
}

function Activity({ id, myId }: { id: string; myId: string }) {
  const listing = useLoad(id, () => getListing(id));
  const [flash, setFlash] = useState<string | null>(null);
  // Düzenleme ekranından dönünce güncel hâl gösterilsin.
  useRefreshOnFocus(listing.reload);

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
  const isOrganizer = data.viewer.role === 'organizer';
  const showMessageBoard = (isOrganizer || data.viewer.role === 'participant') && data.status !== 'cancelled';
  const changed = (message: string) => {
    setFlash(message);
    listing.reload();
  };
  const places = data.waitlistOnly
    ? 'Full · waitlist open'
    : `${data.placesLeft} of ${data.capacity} places left`;
  const minimum = minimumLabel(data);

  return (
    <Screen automaticallyAdjustKeyboardInsets={showMessageBoard || !isOrganizer}>
      <Heading>{data.title}</Heading>
      <Body muted>{`${data.category.name} · ${formatDateTime(data.startTime)} · ${formatDuration(data.durationMinutes)}`}</Body>
      {data.status === 'cancelled' && data.cancelReason ? (
        <Alert>{`This activity was cancelled automatically: ${data.cancelReason}.`}</Alert>
      ) : (
        STATUS_NOTE[data.status] && <Body>{STATUS_NOTE[data.status]}</Body>
      )}
      {flash && <Status>{flash}</Status>}

      <Section title="Details">
        <Body>{data.exactLocation ? data.exactLocation.address : `${data.publicArea.district}, ${data.publicArea.city}`}</Body>
        {!data.exactLocation && <Body muted>The exact meeting point is shown once you are approved.</Body>}
        <Body>{places}</Body>
        {minimum && (
          <>
            <Body>{data.status === 'open' || data.status === 'full' ? minimum : `Minimum: ${data.minParticipants} people`}</Body>
            {(data.status === 'open' || data.status === 'full') && (
              <Body muted>
                Including the organizer. If fewer people have joined 3 hours before the start, the activity is cancelled automatically.
              </Body>
            )}
          </>
        )}
        <Body>{`${data.difficulty[0]!.toUpperCase()}${data.difficulty.slice(1)} · ${formatCost(data.cost)}`}</Body>
        {data.club && <Body muted>{`Organized with ${data.club.name}`}</Body>}
        {data.audience !== 'everyone' && (
          <Body muted>
            {data.audience === 'verified_students'
              ? 'Only verified students can join.'
              : data.audience === 'one_university'
                ? `Only students of ${data.restrictedUniversity?.name ?? 'one university'} can join.`
                : 'Only club members can join.'}
          </Body>
        )}
      </Section>

      <Section title="About">
        <Body>{data.description}</Body>
        {data.requirements && <Body muted>{`Bring: ${data.requirements}`}</Body>}
      </Section>

      <Section title="Organizer">
        <Person user={data.organizer} />
      </Section>

      {isOrganizer && <OrganizerActions listing={data} onChanged={changed} />}
      {isOrganizer ? <OrganizerPanel listing={data} onChanged={changed} /> : <JoinPanel listing={data} onChanged={changed} />}
      {showMessageBoard && (
        <MessageBoard listingId={data.id} myId={myId} isOrganizer={isOrganizer} />
      )}
      <AfterActivity listing={data} />
      {!isOrganizer && <ReportButton targetType="listing" targetId={data.id} />}
    </Screen>
  );
}
