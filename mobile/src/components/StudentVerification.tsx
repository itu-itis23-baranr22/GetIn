import { useState } from 'react';
import { Text, TextInput } from 'react-native';
import { errorMessage, fieldErrors, problemCode } from '../api/client';
import { requestStudentVerification } from '../api/endpoints';
import { useAuth } from '../auth/AuthProvider';
import { formatDateTime } from '../format';
import { theme } from '../theme';
import { Alert, Body, Button, Section, Status, styles as ui } from './ui';

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/**
 * Öğrenci doğrulama (US-07, FR-07): okul adresine 24 saat geçerli link gider. Link web'de ya da
 * uygulamada (`getin://verify-student?token=…`) açılınca hesap doğrulanır; burada durum yenilenir.
 */
export function StudentVerification() {
  const { user, refreshUser, updateUser } = useAuth();
  const [email, setEmail] = useState(user?.pendingStudentVerification?.email ?? '');
  const [emailError, setEmailError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [justSent, setJustSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [checking, setChecking] = useState(false);
  if (!user) return null;

  if (user.verifiedStudent) {
    return (
      <Section title="Student verification">
        <Status>{`✓ You are a verified student of ${user.verifiedStudent.universityName}.`}</Status>
      </Section>
    );
  }

  const pending = user.pendingStudentVerification;

  async function send() {
    const trimmed = email.trim();
    setError(null);
    setJustSent(false);
    if (!EMAIL.test(trimmed)) {
      setEmailError('Enter your university email address.');
      return;
    }
    setEmailError(null);
    setBusy(true);
    const startedFor = user!.id;
    try {
      const result = await requestStudentVerification(trimmed);
      updateUser((current) => (current.id === startedFor ? { ...current, pendingStudentVerification: result } : current));
      setJustSent(true);
    } catch (caught) {
      const code = problemCode(caught);
      if (code === 'ALREADY_EXISTS') {
        // Başka bir cihazda doğrulanmış: güncel profili getir.
        await refreshUser().catch(() => setError(errorMessage(caught)));
      } else if (code === 'UNRECOGNISED_DOMAIN' || code === 'STUDENT_EMAIL_ALREADY_USED') {
        setEmailError(errorMessage(caught));
      } else {
        const fields = fieldErrors(caught);
        if (fields.email) setEmailError(fields.email);
        else setError(errorMessage(caught));
      }
    } finally {
      setBusy(false);
    }
  }

  async function check() {
    setChecking(true);
    setError(null);
    try {
      await refreshUser();
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setChecking(false);
    }
  }

  return (
    <Section title="Student verification">
      <Body muted>Confirm your university email to get the verified student badge on your profile and activities.</Body>
      {pending && (
        <Status>
          {justSent
            ? `We sent a link to ${pending.email}. It is valid for 24 hours. Open it on any device to finish verifying.`
            : `A link was sent to ${pending.email}. It is valid until ${formatDateTime(pending.expiresAt)}. You can request a new one; the older link stops working.`}
        </Status>
      )}
      {error && <Alert>{error}</Alert>}
      <Text style={ui.label}>University email</Text>
      <TextInput
        accessibilityLabel="University email"
        autoCapitalize="none"
        autoComplete="email"
        keyboardType="email-address"
        placeholder="name@itu.edu.tr"
        placeholderTextColor={theme.colors.muted}
        value={email}
        onChangeText={setEmail}
        style={ui.input}
      />
      {emailError && <Text style={ui.fieldError}>{emailError}</Text>}
      <Button label={busy ? 'Sending…' : pending ? 'Send a new link' : 'Send verification link'} disabled={busy} onPress={send} />
      {pending && (
        <Button variant="outline" label={checking ? 'Checking…' : 'I opened the link'} disabled={checking} onPress={check} />
      )}
    </Section>
  );
}
