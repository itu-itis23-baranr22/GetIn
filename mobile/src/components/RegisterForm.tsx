import { Link } from 'expo-router';
import { useState } from 'react';
import { Pressable, Text, TextInput, View } from 'react-native';
import { errorMessage, fieldErrors } from '../api/client';
import { useAuth } from '../auth/AuthProvider';
import { Alert, Button, Section, styles } from './ui';

function Confirmation({ label, checked, toggle }: { label: string; checked: boolean; toggle: () => void }) {
  return (
    <Pressable accessibilityRole="checkbox" accessibilityState={{ checked }} onPress={toggle} style={styles.row}>
      <Text style={styles.label}>{checked ? '☑' : '☐'}</Text>
      <Text style={styles.body}>{label}</Text>
    </Pressable>
  );
}

export function RegisterForm({ openSignIn }: { openSignIn: () => void }) {
  const { signUp } = useAuth();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [isAdult, setIsAdult] = useState(false);
  const [privacyAccepted, setPrivacyAccepted] = useState(false);
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    if (busy) return;
    const missing: Record<string, string> = {};
    if (!name.trim()) missing.name = 'Enter your name.';
    if (!email.trim()) missing.email = 'Enter your email.';
    if (password.length < 8) missing.password = 'Use at least 8 characters.';
    if (!isAdult) missing.isAdult = 'Confirm you are at least 18 years old.';
    if (!privacyAccepted) missing.privacyNoticeAccepted = 'Read and accept the privacy notice.';
    setErrors(missing);
    setError(null);
    if (Object.keys(missing).length || !isAdult || !privacyAccepted) return;
    setBusy(true);
    try {
      await signUp({ name: name.trim(), email: email.trim(), password, isAdult, privacyNoticeAccepted: privacyAccepted });
    } catch (caught) {
      const fields = fieldErrors(caught);
      setErrors(fields);
      if (Object.keys(fields).length === 0) setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Section title="Create an account">
      {error && <Alert>{error}</Alert>}
      <View>
        <Text style={styles.label}>Name</Text>
        <TextInput accessibilityLabel="Name" autoComplete="name" maxLength={60} value={name} onChangeText={setName} style={styles.input} />
        {errors.name && <Text style={styles.fieldError}>{errors.name}</Text>}
      </View>
      <View>
        <Text style={styles.label}>Email</Text>
        <TextInput accessibilityLabel="Email" autoCapitalize="none" autoComplete="email" keyboardType="email-address"
          value={email} onChangeText={setEmail} style={styles.input} />
        {errors.email && <Text style={styles.fieldError}>{errors.email}</Text>}
      </View>
      <View>
        <Text style={styles.label}>Password</Text>
        <TextInput accessibilityLabel="Password" autoCapitalize="none" autoComplete="new-password" secureTextEntry
          value={password} onChangeText={setPassword} style={styles.input} />
        {errors.password && <Text style={styles.fieldError}>{errors.password}</Text>}
      </View>
      <Confirmation label="I am at least 18 years old" checked={isAdult} toggle={() => setIsAdult(!isAdult)} />
      {errors.isAdult && <Text style={styles.fieldError}>{errors.isAdult}</Text>}
      <Link href="/privacy"><Text style={styles.label}>Read the privacy notice</Text></Link>
      <Confirmation label="I have read and accept the privacy notice" checked={privacyAccepted}
        toggle={() => setPrivacyAccepted(!privacyAccepted)} />
      {errors.privacyNoticeAccepted && <Text style={styles.fieldError}>{errors.privacyNoticeAccepted}</Text>}
      <Button label={busy ? 'Creating account…' : 'Create account'} disabled={busy} onPress={submit} />
      <Button variant="outline" label="Back to sign in" disabled={busy} onPress={openSignIn} />
    </Section>
  );
}
