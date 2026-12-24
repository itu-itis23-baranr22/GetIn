import { useState } from 'react';
import { StyleSheet, Switch, Text, View } from 'react-native';
import { errorMessage } from '../api/client';
import { getNotificationPreferences, putNotificationPreferences, type PushPreference } from '../api/endpoints';
import { useAuth } from '../auth/AuthProvider';
import { LoginForm } from '../components/LoginForm';
import { Alert, Body, Button, Heading, Loading, Screen, Section, Status } from '../components/ui';
import { useLoad } from '../components/useLoad';
import { registerForPush, type PushSetup } from '../push';
import { theme } from '../theme';

/** Bildirim türlerinin okunur adları (US-38); listede olmayan tür kendi adıyla gösterilir. */
const TYPE_LABEL: Record<string, string> = {
  join_request_received: 'Someone asks to join my activity',
  membership_request_received: 'Someone asks to join my club',
  join_request_approved: 'My request is approved',
  join_request_rejected: 'My request is declined',
  join_request_expired: 'My request expired',
  join_request_waitlisted: 'I am put on a waitlist',
  waitlist_offer: 'A place is offered to me',
  waitlist_offer_expired: 'A place offer expired',
  participant_removed: 'I am removed from an activity',
  participant_left: 'Someone leaves my activity',
  listing_changed: 'An activity I joined changes',
  listing_cancelled: 'An activity I joined is cancelled',
  participants_needed: 'More participants are needed for my activity',
  listing_removed: 'An activity is removed by moderators',
  new_message: 'New message on an activity board',
  activity_reminder: 'Reminder before an activity',
  rating_window_opened: 'Ratings open after an activity',
  marked_no_show: 'I am marked as a no-show',
  dispute_decided: 'My no-show dispute is decided',
  club_request_decided: 'My club request is decided',
  content_under_review: 'My content is under review',
  content_restored: 'My content is restored',
  content_removed: 'My content is removed',
  account_suspended: 'My account is suspended',
};

const SETUP_MESSAGE: Record<PushSetup, string> = {
  registered: 'Push notifications are on for this device.',
  denied: 'Notifications are turned off for GetIn in your phone’s settings.',
  unsupported: 'Push works in the installed app on a phone, not in Expo Go or a simulator.',
  unconfigured: 'Push is not set up for this build yet.',
};

/** Push ayarları (US-38): bu cihazı kaydetme ve tür başına aç/kapat. Kapalı türde uygulama içi bildirim yine gelir. */
export default function NotificationSettingsScreen() {
  const { user } = useAuth();
  if (!user) {
    return (
      <Screen>
        <LoginForm />
      </Screen>
    );
  }
  return <Settings key={user.id} userId={user.id} />;
}

function Settings({ userId }: { userId: string }) {
  const preferences = useLoad(userId, getNotificationPreferences);
  const [push, setPush] = useState<PushPreference[] | null>(null);
  const [setup, setSetup] = useState<PushSetup | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function enableDevice() {
    setBusy(true);
    setError(null);
    try {
      setSetup(await registerForPush());
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  async function toggle(list: PushPreference[], type: string, enabled: boolean) {
    const next = list.map((item) => (item.type === type ? { ...item, enabled } : item));
    setPush(next);
    setError(null);
    try {
      setPush((await putNotificationPreferences(next)).push);
    } catch (caught) {
      setPush(list);
      setError(errorMessage(caught));
    }
  }

  let content;
  if (!preferences.value) content = <Loading label="Loading settings…" />;
  else if (preferences.value.kind === 'error') {
    content = (
      <>
        <Alert>{preferences.value.message}</Alert>
        <Button variant="outline" label="Try again" onPress={preferences.reload} />
      </>
    );
  } else {
    const list = push ?? preferences.value.data.push;
    content = list.map((item) => {
      const label = TYPE_LABEL[item.type] ?? item.type.replaceAll('_', ' ');
      return (
        <View key={item.type} style={styles.row}>
          <Text style={styles.label}>{label}</Text>
          <Switch accessibilityLabel={label} value={item.enabled} onValueChange={(enabled) => void toggle(list, item.type, enabled)} />
        </View>
      );
    });
  }

  return (
    <Screen>
      <Heading>Notification settings</Heading>
      <Section title="This device">
        {setup && (setup === 'registered' ? <Status>{SETUP_MESSAGE[setup]}</Status> : <Alert>{SETUP_MESSAGE[setup]}</Alert>)}
        <Button variant="outline" label={busy ? 'Turning on…' : 'Turn on push for this device'} disabled={busy} onPress={enableDevice} />
      </Section>
      <Section title="Push me when">
        <Body muted>Turned-off types still appear in the Notifications tab.</Body>
        {error && <Alert>{error}</Alert>}
        {content}
      </Section>
    </Screen>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: theme.spacing.small, paddingVertical: 6 },
  label: { flex: 1, color: theme.colors.foreground, fontSize: 15 },
});
