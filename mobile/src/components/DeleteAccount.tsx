import { useState } from 'react';
import { StyleSheet, Text, TextInput, View } from 'react-native';
import { errorMessage, fieldErrors } from '../api/client';
import { useAuth } from '../auth/AuthProvider';
import { theme } from '../theme';
import { Alert, Body, Button, Section, styles as ui } from './ui';

/** Web ile aynı metinler (web/src/components/DeleteAccount.tsx); backend: app/services/account_service.py. */
export const CONSEQUENCES = [
  'Your name, email address, photo, bio, interests and student verification are removed.',
  'Your upcoming listings are cancelled and the participants are notified.',
  'You leave the activities you joined, without a penalty. Your places go to the waitlist.',
  'Your messages stay on the boards, shown as written by “Deleted user”.',
  'The ratings you received are deleted. The ratings you gave still count, without your name.',
  'If you are the only administrator of a club, its longest-standing member takes over. A club without other members is closed.',
];

/**
 * Kendi profilimde hesabı silme (US-06; FR-06.1 – FR-06.6). Önce sonuçları gösterir, şifreyle onay
 * ister (NFR-09.2). Başarılı olunca oturum kapanır ve `onDeleted` çağrılır; hata olursa oturum açık kalır.
 */
export function DeleteAccount({ onDeleted }: { onDeleted: () => void }) {
  const { deleteAccount } = useAuth();
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState('');
  const [passwordError, setPasswordError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function close() {
    setOpen(false);
    setPassword('');
    setPasswordError(null);
    setError(null);
  }

  async function submit() {
    if (busy) return;
    setError(null);
    if (!password) {
      setPasswordError('Enter your password.');
      return;
    }
    setPasswordError(null);
    setBusy(true);
    try {
      await deleteAccount(password);
    } catch (caught) {
      setBusy(false);
      const fields = fieldErrors(caught);
      if (fields.password) setPasswordError(fields.password);
      else setError(errorMessage(caught));
      return;
    }
    // Oturum kapandı; bu bileşen profil ekranıyla birlikte kalkar.
    onDeleted();
  }

  if (!open) {
    return <Button variant="ghost" label="Delete account" onPress={() => setOpen(true)} />;
  }

  return (
    <Section title="Delete account">
      <Text style={[ui.body, styles.strong]}>This is permanent and cannot be undone.</Text>
      {CONSEQUENCES.map((item) => <Body key={item}>{`• ${item}`}</Body>)}
      {error && <Alert>{error}</Alert>}
      <View style={styles.field}>
        <Text style={ui.label}>Enter your password to confirm</Text>
        <TextInput
          accessibilityLabel="Enter your password to confirm"
          autoCapitalize="none"
          autoComplete="current-password"
          secureTextEntry
          textContentType="password"
          editable={!busy}
          value={password}
          onChangeText={setPassword}
          onSubmitEditing={submit}
          style={ui.input}
        />
        {passwordError && <Text style={ui.fieldError}>{passwordError}</Text>}
      </View>
      <Button label={busy ? 'Deleting…' : 'Delete my account'} disabled={busy} onPress={submit} />
      <Button variant="outline" label="Keep my account" disabled={busy} onPress={close} />
    </Section>
  );
}

const styles = StyleSheet.create({
  strong: { fontWeight: '700' },
  field: { gap: theme.spacing.small - 2 },
});
