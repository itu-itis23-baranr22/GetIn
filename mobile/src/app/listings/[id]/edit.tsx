import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { errorMessage, fieldErrors } from '../../../api/client';
import { getListing, updateListing } from '../../../api/endpoints';
import type { ListingDetail } from '../../../api/types';
import { useAuth } from '../../../auth/AuthProvider';
import { ListingForm } from '../../../components/ListingForm';
import { LoginForm } from '../../../components/LoginForm';
import { Alert, Body, Button, Heading, Loading, Screen } from '../../../components/ui';
import { useLoad } from '../../../components/useLoad';
import {
  mapServerErrors,
  minParticipantsLocked,
  toFormValues,
  toUpdateInput,
  validateListing,
  type ListingFormErrors,
  type ListingFormValues,
  type MinParticipantsRules,
} from '../../../listing-form';

/** İlan düzenleme (US-10): yalnızca organizatör, ilan açıkken ya da doluyken. */
export default function EditListingScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { user } = useAuth();
  if (!user) {
    return (
      <Screen>
        <LoginForm />
      </Screen>
    );
  }
  return <EditListing key={user.id} id={id} />;
}

function EditListing({ id }: { id: string }) {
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
  if (data.viewer.role !== 'organizer' || (data.status !== 'open' && data.status !== 'full')) {
    return (
      <Screen>
        <Alert>Only the organizer can edit an activity before it starts.</Alert>
      </Screen>
    );
  }
  return <EditForm listing={data} />;
}

function EditForm({ listing }: { listing: ListingDetail }) {
  const router = useRouter();
  const [initial] = useState<ListingFormValues>(() => toFormValues(listing));
  const [values, setValues] = useState<ListingFormValues>(initial);
  const [errors, setErrors] = useState<ListingFormErrors>({});
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const minRules: MinParticipantsRules = {
    initial: listing.minParticipants,
    initialStart: listing.startTime,
    someoneJoined: listing.participantCount > 1,
  };
  const minLocked = minParticipantsLocked(minRules);

  async function save() {
    const found = validateListing(values, new Date(), minRules);
    setErrors(found);
    setError(null);
    if (Object.keys(found).length > 0) {
      setError('Check the highlighted fields.');
      return;
    }
    const patch = toUpdateInput(initial, values);
    if (Object.keys(patch).length === 0) {
      router.back();
      return;
    }
    setBusy(true);
    try {
      await updateListing(listing.id, patch);
      router.back();
    } catch (caught) {
      const server = mapServerErrors(fieldErrors(caught));
      setErrors(server);
      setError(Object.keys(server).length > 0 ? 'Check the highlighted fields.' : errorMessage(caught));
      setBusy(false);
    }
  }

  return (
    <Screen>
      <Heading>Edit activity</Heading>
      <Body muted>Approved participants are notified if you change the date, time or meeting point.</Body>
      <ListingForm
        values={values}
        errors={errors}
        minParticipantsLocked={minLocked}
        onChange={(patch) => setValues((previous) => ({ ...previous, ...patch }))}
      />
      {error && <Alert>{error}</Alert>}
      <Button label={busy ? 'Saving…' : 'Save changes'} disabled={busy} onPress={save} />
    </Screen>
  );
}
