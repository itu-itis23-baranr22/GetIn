import { useRouter } from 'expo-router';
import { useState } from 'react';
import { errorMessage, fieldErrors } from '../../api/client';
import { createListing } from '../../api/endpoints';
import { useAuth } from '../../auth/AuthProvider';
import { DescribeBox } from '../../components/DescribeBox';
import { ListingForm } from '../../components/ListingForm';
import { LoginForm } from '../../components/LoginForm';
import { Alert, Body, Button, Heading, Screen } from '../../components/ui';
import {
  EMPTY_LISTING,
  mapServerErrors,
  toCreateInput,
  validateListing,
  type ListingFormErrors,
  type ListingFormValues,
} from '../../listing-form';
import { applyDraft } from '../../listing-draft';

/** Yeni ilan (US-09): yayımlanınca ilan ekranı açılır. */
export default function NewListingScreen() {
  const { user } = useAuth();
  const router = useRouter();
  const [values, setValues] = useState<ListingFormValues>(EMPTY_LISTING);
  const [errors, setErrors] = useState<ListingFormErrors>({});
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (!user) {
    return (
      <Screen>
        <LoginForm />
      </Screen>
    );
  }

  async function publish() {
    const found = validateListing(values);
    setErrors(found);
    setError(null);
    if (Object.keys(found).length > 0) {
      setError('Check the highlighted fields.');
      return;
    }
    setBusy(true);
    try {
      const listing = await createListing(toCreateInput(values));
      router.replace({ pathname: '/activity/[id]', params: { id: listing.id } });
    } catch (caught) {
      const server = mapServerErrors(fieldErrors(caught));
      setErrors(server);
      setError(Object.keys(server).length > 0 ? 'Check the highlighted fields.' : errorMessage(caught));
      setBusy(false);
    }
  }

  return (
    <Screen>
      <Heading>New activity</Heading>
      <Body muted>Others see the district until you approve them; the exact meeting point stays private.</Body>
      <ListingForm
        values={values}
        errors={errors}
        onChange={(patch) => setValues((previous) => ({ ...previous, ...patch }))}
        aboveFields={<DescribeBox onDraft={(draft) => {
          setValues((previous) => ({ ...previous, ...applyDraft(previous, draft) }));
          setErrors({});
        }} />}
      />
      {error && <Alert>{error}</Alert>}
      <Button label={busy ? 'Publishing…' : 'Publish activity'} disabled={busy} onPress={publish} />
    </Screen>
  );
}
