import { useEffect, useState } from 'react';
import { Text, TextInput, View } from 'react-native';
import { errorMessage, fieldErrors, problemCode } from '../api/client';
import {
  acceptOffer,
  declineOffer,
  getMyJoinRequests,
  JOIN_MESSAGE_MAX,
  sendJoinRequest,
  withdrawJoinRequest,
} from '../api/endpoints';
import type { JoinRequest, ListingDetail } from '../api/types';
import { formatDateTime } from '../format';
import { joinResultMessage } from '../participation';
import { Alert, Body, Button, Section, styles as ui } from './ui';

const DAY_MS = 24 * 60 * 60 * 1000;

/**
 * Katılımcı tarafı (US-18, US-20, US-21): istek gönderme, durum, geri çekme, ayrılma ve bekleme
 * listesi teklifine cevap. Her işlemden sonra ilan yeniden yüklenir (`onChanged`): onaylanan kullanıcı
 * tam buluşma noktasını ancak yeni yanıtla görür (FR-13).
 */
export function JoinPanel({ listing, onChanged }: { listing: ListingDetail; onChanged: (message: string) => void }) {
  const [message, setMessage] = useState('');
  const [fieldError, setFieldError] = useState<string | undefined>();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [confirmingLeave, setConfirmingLeave] = useState(false);
  const [startsWithinADay, setStartsWithinADay] = useState(false);
  // Bekleme listesi sırası ve teklif süresi ilan yanıtında yok; kendi isteklerimden bulunur.
  const [details, setDetails] = useState<{ key: string; request: JoinRequest | null } | null>(null);

  const { joinRequestId, joinRequestStatus } = listing.viewer;
  const needsDetails = joinRequestId !== null && (joinRequestStatus === 'waitlisted' || joinRequestStatus === 'offered');
  const detailsKey = `${joinRequestId}|${joinRequestStatus}|${listing.updatedAt}`;

  useEffect(() => {
    if (!needsDetails || !joinRequestStatus) return;
    let active = true;
    getMyJoinRequests({ statuses: [joinRequestStatus], upcomingOnly: false })
      .then((page) => page.items.find((item) => item.id === joinRequestId) ?? null)
      .catch(() => null) // Ayrıntı alınamazsa yalnızca durum gösterilir.
      .then((request) => {
        if (active) setDetails({ key: detailsKey, request });
      });
    return () => {
      active = false;
    };
  }, [needsDetails, joinRequestId, joinRequestStatus, detailsKey]);
  const request = details?.key === detailsKey ? details.request : null;

  async function run(action: () => Promise<string>) {
    if (busy) return;
    setBusy(true);
    setError(null);
    setFieldError(undefined);
    try {
      const text = await action();
      setConfirmingLeave(false);
      onChanged(text);
    } catch (caught) {
      const code = problemCode(caught);
      const fields = fieldErrors(caught);
      if (fields.message) setFieldError(fields.message);
      // Durum bu arada değişmiş (ör. başka cihazda veya süresi dolmuş teklif): güncel hâl gösterilsin (US-18-S2).
      else if (code === 'ALREADY_REQUESTED' || code === 'INVALID_REQUEST_STATE' || code === 'OFFER_EXPIRED') {
        onChanged(errorMessage(caught));
      }
      else setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  const joinable = listing.status === 'open' || listing.status === 'full';
  const errorBox = error && <Alert>{error}</Alert>;

  if (joinRequestStatus === 'approved') {
    if (!joinable) return null;
    return (
      <Section title="Participation">
        {errorBox}
        <Body>You are going.</Body>
        {confirmingLeave ? (
          <>
            <Body>
              {'Leave this activity? Your place will be offered to the next person on the waitlist.'
                + (startsWithinADay
                  ? ' It starts in less than 24 hours: leaving now counts as a last-minute cancellation and lowers your trust score.'
                  : '')}
            </Body>
            <View style={ui.row}>
              <Button label={busy ? 'Leaving…' : 'Yes, leave'} disabled={busy} onPress={() => run(async () => {
                const result = await withdrawJoinRequest(joinRequestId!);
                return result.lastMinuteCancellation
                  ? 'You left the activity. This was recorded as a last-minute cancellation.'
                  : 'You left the activity.';
              })} />
              <Button variant="ghost" label="Stay" disabled={busy} onPress={() => setConfirmingLeave(false)} />
            </View>
          </>
        ) : (
          <Button variant="outline" label="Leave activity" onPress={() => {
            setStartsWithinADay(Date.parse(listing.startTime) - Date.now() < DAY_MS);
            setConfirmingLeave(true);
          }} />
        )}
      </Section>
    );
  }

  if (joinRequestStatus === 'pending' || joinRequestStatus === 'waitlisted') {
    const waitlisted = joinRequestStatus === 'waitlisted';
    return (
      <Section title="Participation">
        {errorBox}
        <Body>
          {waitlisted
            ? request?.waitlistPosition ? `You are #${request.waitlistPosition} on the waitlist.` : 'You are on the waitlist.'
            : 'Your request is waiting for the organizer’s decision.'}
        </Body>
        {waitlisted && <Body muted>If a place becomes free you will get an offer and have to confirm it.</Body>}
        <Button variant="outline" disabled={busy}
          label={busy ? 'Withdrawing…' : waitlisted ? 'Leave the waitlist' : 'Withdraw request'}
          onPress={() => run(async () => {
            await withdrawJoinRequest(joinRequestId!);
            return waitlisted ? 'You left the waitlist.' : 'Your request was withdrawn.';
          })} />
      </Section>
    );
  }

  if (joinRequestStatus === 'offered') {
    return (
      <Section title="Participation">
        {errorBox}
        <Body>A place became free for you.</Body>
        <Body muted>
          {request?.offer
            ? `Confirm before ${formatDateTime(request.offer.expiresAt)}, otherwise the place goes to the next person.`
            : 'Confirm soon, otherwise the place goes to the next person.'}
        </Body>
        <View style={ui.row}>
          <Button label="I'm joining" disabled={busy} onPress={() => run(async () => {
            await acceptOffer(joinRequestId!);
            return "You're in! The exact meeting point is now shown.";
          })} />
          <Button variant="outline" label="I can't come" disabled={busy} onPress={() => run(async () => {
            await declineOffer(joinRequestId!);
            return 'You declined the place. No cancellation is recorded.';
          })} />
        </View>
      </Section>
    );
  }

  if (joinRequestStatus === 'rejected' || joinRequestStatus === 'removed') {
    const text =
      joinRequestStatus === 'rejected'
        ? 'The organizer declined your request for this activity.'
        : listing.viewer.removalReason
          ? 'You were removed from this activity after repeated flagged messages.'
          : 'The organizer removed you from this activity.';
    return (
      <Section title="Participation">
        <Body muted>{text}</Body>
      </Section>
    );
  }

  // İstek yok, ya da geri çekilmiş / süresi dolmuş: yeniden istenebilir.
  if (!joinable) return null;

  function submit() {
    if (message.trim().length > JOIN_MESSAGE_MAX) {
      setFieldError(`Message must be at most ${JOIN_MESSAGE_MAX} characters.`);
      return;
    }
    void run(async () => joinResultMessage(await sendJoinRequest(listing.id, message.trim() || null)));
  }

  const action = listing.waitlistOnly ? 'Join the waitlist' : listing.joinMode === 'open' ? 'Join' : 'Request to join';
  return (
    <Section title="Participation">
      {errorBox}
      {joinRequestStatus === 'expired' && <Body muted>Your earlier request or offer expired.</Body>}
      <Body>
        {listing.waitlistOnly
          ? 'This activity is full. You can join the waitlist.'
          : listing.joinMode === 'open'
            ? 'You join right away while there are free places.'
            : 'The organizer approves each request.'}
      </Body>
      <Text style={ui.label}>Message to the organizer (optional)</Text>
      <TextInput
        accessibilityLabel="Message to the organizer (optional)"
        multiline
        value={message}
        onChangeText={setMessage}
        style={[ui.input, { minHeight: 72, textAlignVertical: 'top' }]}
      />
      <Body muted>{`${message.trim().length} / ${JOIN_MESSAGE_MAX} characters.`}</Body>
      {fieldError && <Text style={ui.fieldError}>{fieldError}</Text>}
      <Button label={busy ? 'Sending…' : action} disabled={busy} onPress={submit} />
    </Section>
  );
}
