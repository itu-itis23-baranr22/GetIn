import { useState } from 'react';
import { View } from 'react-native';
import { errorMessage, problemCode } from '../api/client';
import {
  approveJoinRequest,
  getListingJoinRequests,
  getParticipants,
  rejectJoinRequest,
  removeParticipant,
} from '../api/endpoints';
import type { ListingDetail } from '../api/types';
import { formatDateTime } from '../format';
import { Person } from './Person';
import { Alert, Body, Button, Loading, Section, styles as ui } from './ui';
import { useLoad } from './useLoad';

/**
 * Organizatör tarafı (US-19): bekleyen istekleri onaylar/reddeder, bekleme listesini görür,
 * katılımcı çıkarır. Her işlemden sonra ilan (ve bu panel) yeniden yüklenir.
 */
export function OrganizerPanel({ listing, onChanged }: { listing: ListingDetail; onChanged: (message: string) => void }) {
  // İlanın durumu/yer sayısı değiştiğinde (ör. düzenleme dönüşü) de panel tazelenir.
  const data = useLoad(`${listing.id}|${listing.updatedAt}|${listing.placesLeft}|${listing.status}`, async () => {
    const [requests, participants] = await Promise.all([getListingJoinRequests(listing.id), getParticipants(listing.id)]);
    return { requests: requests.items, participants: participants.items };
  });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [confirmRemove, setConfirmRemove] = useState<string | null>(null);

  async function run(action: () => Promise<string>) {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      const text = await action();
      setConfirmRemove(null);
      data.reload();
      onChanged(text);
    } catch (caught) {
      const code = problemCode(caught);
      // US-19-S3: son yer bu arada dolduysa backend isteği bekleme listesine aldı; güncel hâli göster.
      if (code === 'LISTING_FULL' || code === 'INVALID_REQUEST_STATE') {
        data.reload();
        onChanged(errorMessage(caught));
      } else setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  if (!data.value) return <Loading label="Loading requests…" />;
  if (data.value.kind === 'error') return <Alert>{data.value.message}</Alert>;
  const { requests, participants } = data.value.data;
  const editable = listing.status === 'open' || listing.status === 'full';
  const pending = requests.filter((item) => item.status === 'pending');
  const waitlist = requests.filter((item) => item.status !== 'pending');

  return (
    <>
      {error && <Alert>{error}</Alert>}
      <Section title="Join requests">
        {pending.length === 0 ? (
          <Body muted>No requests are waiting.</Body>
        ) : pending.map((request) => (
          <View key={request.id} style={ui.listItem}>
            <Person user={request.applicant} />
            <Body muted>{`Requested ${formatDateTime(request.createdAt)}`}</Body>
            {request.message && <Body>{`“${request.message}”`}</Body>}
            {editable && (
              <View style={ui.row}>
                <Button label="Approve" accessibilityLabel={`Approve ${request.applicant.displayName}`} disabled={busy}
                  onPress={() => run(async () => {
                    await approveJoinRequest(request.id);
                    return `${request.applicant.displayName} is approved.`;
                  })} />
                <Button variant="outline" label="Decline" accessibilityLabel={`Decline ${request.applicant.displayName}`}
                  disabled={busy} onPress={() => run(async () => {
                    await rejectJoinRequest(request.id);
                    return `${request.applicant.displayName}'s request was declined.`;
                  })} />
              </View>
            )}
          </View>
        ))}
      </Section>

      {waitlist.length > 0 && (
        <Section title="Waitlist">
          {waitlist.map((request) => (
            <View key={request.id} style={ui.listItem}>
              <Body muted>{request.waitlistPosition ? `#${request.waitlistPosition}` : 'Offered'}</Body>
              <Person user={request.applicant} />
              {request.status === 'offered' && request.offer && (
                <Body muted>{`Place offered until ${formatDateTime(request.offer.expiresAt)}`}</Body>
              )}
              {editable && request.status === 'waitlisted' && (
                <Button variant="ghost" label="Decline" accessibilityLabel={`Decline ${request.applicant.displayName}`}
                  disabled={busy} onPress={() => run(async () => {
                    await rejectJoinRequest(request.id);
                    return `${request.applicant.displayName} was removed from the waitlist.`;
                  })} />
              )}
            </View>
          ))}
        </Section>
      )}

      <Section title={`Participants (${participants.length} of ${listing.capacity})`}>
        {participants.length === 0 ? (
          <Body muted>Nobody has joined yet.</Body>
        ) : participants.map((participant) => (
          <View key={participant.joinRequestId} style={ui.listItem}>
            <Person user={participant.user} />
            {participant.promotedFromWaitlist && <Body muted>From the waitlist</Body>}
            {editable && (confirmRemove === participant.joinRequestId ? (
              <View style={ui.row}>
                <Button label={busy ? 'Removing…' : 'Yes, remove'} disabled={busy}
                  accessibilityLabel={`Confirm removing ${participant.user.displayName}`}
                  onPress={() => run(async () => {
                    await removeParticipant(participant.joinRequestId);
                    return `${participant.user.displayName} was removed.`;
                  })} />
                <Button variant="ghost" label="Cancel" disabled={busy} onPress={() => setConfirmRemove(null)} />
              </View>
            ) : (
              <Button variant="ghost" label="Remove" accessibilityLabel={`Remove ${participant.user.displayName}`}
                disabled={busy} onPress={() => setConfirmRemove(participant.joinRequestId)} />
            ))}
          </View>
        ))}
      </Section>
    </>
  );
}
