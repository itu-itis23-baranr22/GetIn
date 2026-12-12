import { useRouter } from 'expo-router';
import { useState } from 'react';
import { Text, TextInput, View } from 'react-native';
import { errorMessage } from '../api/client';
import { cancelListing } from '../api/endpoints';
import type { ListingDetail } from '../api/types';
import { REASON_MAX } from '../listing-form';
import { Alert, Body, Button, Section, styles as ui } from './ui';

const DAY_MS = 24 * 60 * 60 * 1000;

/** Organizatörün düzenleme (US-10) ve iptal (US-11) işlemleri; yalnızca ilan açıkken ya da doluyken. */
export function OrganizerActions({ listing, onChanged }: { listing: ListingDetail; onChanged: (message: string) => void }) {
  const router = useRouter();
  const [confirming, setConfirming] = useState(false);
  const [late, setLate] = useState(false);
  const [reason, setReason] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (listing.status !== 'open' && listing.status !== 'full') return null;

  async function cancel() {
    if (busy) return;
    if (reason.trim().length > REASON_MAX) {
      setError(`Reason must be at most ${REASON_MAX} characters.`);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const result = await cancelListing(listing.id, reason.trim() || null);
      setConfirming(false);
      const notified = result.notifiedUsers === 1 ? '1 person was notified.' : `${result.notifiedUsers} people were notified.`;
      onChanged(result.lateCancellation
        ? `The activity is cancelled. ${notified} This was a late cancellation.`
        : `The activity is cancelled. ${notified}`);
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Section title="Manage">
      {error && <Alert>{error}</Alert>}
      {confirming ? (
        <>
          <Body>
            {'Cancel this activity? Everyone who joined or asked to join is notified.'
              + (late ? ' It starts in less than 24 hours: this counts as a late cancellation and lowers your trust score.' : '')}
          </Body>
          <Text style={ui.label}>Reason (optional)</Text>
          <TextInput accessibilityLabel="Reason for cancelling (optional)" multiline value={reason} onChangeText={setReason}
            style={[ui.input, { minHeight: 72, textAlignVertical: 'top' }]} />
          <View style={ui.row}>
            <Button label={busy ? 'Cancelling…' : 'Yes, cancel activity'} disabled={busy} onPress={cancel} />
            <Button variant="ghost" label="Keep it" disabled={busy} onPress={() => setConfirming(false)} />
          </View>
        </>
      ) : (
        <View style={ui.row}>
          <Button variant="outline" label="Edit activity"
            onPress={() => router.push({ pathname: '/listings/[id]/edit', params: { id: listing.id } })} />
          <Button variant="ghost" label="Cancel activity" onPress={() => {
            setLate(Date.parse(listing.startTime) - Date.now() < DAY_MS);
            setConfirming(true);
          }} />
        </View>
      )}
    </Section>
  );
}
