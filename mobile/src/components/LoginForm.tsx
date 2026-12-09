import { useState } from 'react';
import { StyleSheet, Text, TextInput, View } from 'react-native';
import { errorMessage, fieldErrors } from '../api/client';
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
      {openRegistration && <Button variant="outline" label="Create an account" disabled={busy} onPress={openRegistration} />}
    </Section>
  );
}

const styles = StyleSheet.create({
  field: { gap: theme.spacing.small - 2 },
});
