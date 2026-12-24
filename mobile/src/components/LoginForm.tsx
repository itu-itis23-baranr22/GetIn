import { useState } from 'react';
import { StyleSheet, Text, TextInput, View } from 'react-native';
import { errorMessage, fieldErrors } from '../api/client';
import { requestPasswordReset } from '../api/endpoints';
import { useAuth } from '../auth/AuthProvider';
import { theme } from '../theme';
import { Alert, Button, Section, styles as ui } from './ui';

export function LoginForm({ openRegistration }: { openRegistration?: () => void }) {
  const { signIn } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // Şifremi unuttum (US-32): link e-postayla gelir ve web'de açılır; mobil yalnızca linki ister.
  const [resetting, setResetting] = useState(false);
  const [resetSent, setResetSent] = useState(false);

  async function submit() {
    if (busy) return;
    const missing: Record<string, string> = {};
    if (!email.trim()) missing.email = 'Enter your email.';
    if (!password) missing.password = 'Enter your password.';
    setErrors(missing);
    setError(null);
    if (Object.keys(missing).length > 0) return;
    setBusy(true);
    try {
      await signIn(email.trim(), password);
    } catch (caught) {
      const fields = fieldErrors(caught);
      if (Object.keys(fields).length > 0) setErrors(fields);
      else setError(errorMessage(caught));
      setBusy(false);
    }
  }

  async function sendResetLink() {
    if (busy) return;
    setError(null);
    if (!email.trim()) {
      setErrors({ email: 'Enter your email.' });
      return;
    }
    setErrors({});
    setBusy(true);
    try {
      await requestPasswordReset(email.trim());
      setResetSent(true);
    } catch (caught) {
      const fields = fieldErrors(caught);
      if (Object.keys(fields).length > 0) setErrors(fields);
      else setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  function backToSignIn() {
    setResetting(false);
    setResetSent(false);
    setErrors({});
    setError(null);
  }

  if (resetting) {
    return (
      <Section title="Reset your password">
        {error && <Alert>{error}</Alert>}
        {resetSent ? (
          <Text style={ui.label}>
            If an account exists for this email, we have sent a link to reset your password. The link is valid for 1 hour.
          </Text>
        ) : (
          <>
            <Text style={styles.hint}>Enter the email of your account. We will send you a link to set a new password.</Text>
            <View style={styles.field}>
              <Text style={ui.label}>Email</Text>
              <TextInput
                accessibilityLabel="Email"
                autoCapitalize="none"
                autoComplete="email"
                keyboardType="email-address"
                textContentType="emailAddress"
                value={email}
                onChangeText={setEmail}
                onSubmitEditing={sendResetLink}
                style={ui.input}
              />
              {errors.email && <Text style={ui.fieldError}>{errors.email}</Text>}
            </View>
            <Button label={busy ? 'Sending…' : 'Send reset link'} disabled={busy} onPress={sendResetLink} />
          </>
        )}
        <Button variant="outline" label="Back to sign in" disabled={busy} onPress={backToSignIn} />
      </Section>
    );
  }

  return (
    <Section title="Sign in">
      {error && <Alert>{error}</Alert>}
      <View style={styles.field}>
        <Text style={ui.label}>Email</Text>
        <TextInput
          accessibilityLabel="Email"
          autoCapitalize="none"
          autoComplete="email"
          keyboardType="email-address"
          textContentType="emailAddress"
          value={email}
          onChangeText={setEmail}
          style={ui.input}
        />
        {errors.email && <Text style={ui.fieldError}>{errors.email}</Text>}
      </View>
      <View style={styles.field}>
        <Text style={ui.label}>Password</Text>
        <TextInput
          accessibilityLabel="Password"
          autoCapitalize="none"
          autoComplete="current-password"
          secureTextEntry
          textContentType="password"
          value={password}
          onChangeText={setPassword}
          onSubmitEditing={submit}
          style={ui.input}
        />
        {errors.password && <Text style={ui.fieldError}>{errors.password}</Text>}
      </View>
      <Button label={busy ? 'Signing in…' : 'Sign in'} disabled={busy} onPress={submit} />
      <Button variant="outline" label="Forgot password?" disabled={busy} onPress={() => { setResetting(true); setErrors({}); setError(null); }} />
      {openRegistration && <Button variant="outline" label="Create an account" disabled={busy} onPress={openRegistration} />}
    </Section>
  );
}

const styles = StyleSheet.create({
  field: { gap: theme.spacing.small - 2 },
  hint: { color: theme.colors.muted },
});
