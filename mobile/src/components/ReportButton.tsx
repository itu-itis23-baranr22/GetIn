import { useState } from 'react';
import { StyleSheet, Text, TextInput, View } from 'react-native';
import { errorMessage, fieldErrors, problemCode } from '../api/client';
import { createReport, REPORT_COMMENT_MAX } from '../api/endpoints';
import type { ReportReason, ReportTarget } from '../api/types';
import { theme } from '../theme';
import { Alert, Body, Button, Status, styles as ui } from './ui';

const REASONS: { value: ReportReason; label: string }[] = [
  { value: 'spam', label: 'Spam' },
  { value: 'harassment', label: 'Harassment' },
  { value: 'unsafe_behaviour', label: 'Unsafe behaviour' },
  { value: 'fake_listing', label: 'Fake listing' },
  { value: 'other', label: 'Other' },
];

/** Backend kuralı (ReportCreate.comment): kırpıldıktan sonra en fazla 500 karakter (kod noktası). */
const lengthOf = (text: string) => [...text.trim()].length;

/**
 * İlan, mesaj veya kullanıcı şikâyeti (US-29, FR-47). Form düğmenin yerinde açılır. Aynı hedefi
 * ikinci kez şikâyet etmek 409 ALREADY_EXISTS döner; kullanıcıya hata olarak gösterilmez (US-29-S2).
 */
export function ReportButton({ targetType, targetId, label = `Report ${targetType}`, accessibilityLabel }: {
  targetType: ReportTarget;
  targetId: string;
  label?: string;
  accessibilityLabel?: string;
}) {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState<ReportReason | null>(null);
  const [comment, setComment] = useState('');
  const [invalid, setInvalid] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [outcome, setOutcome] = useState<string | null>(null);

  function show() {
    setReason(null);
    setComment('');
    setInvalid(null);
    setError(null);
    setOpen(true);
  }

  async function submit() {
    if (busy) return;
    const problem = !reason
      ? 'Choose a reason.'
      : lengthOf(comment) > REPORT_COMMENT_MAX
        ? `Details must be at most ${REPORT_COMMENT_MAX} characters.`
        : null;
    setInvalid(problem);
    setError(null);
    if (!reason || problem) return;
    setBusy(true);
    try {
      await createReport({ targetType, targetId, reason, comment: comment.trim() || null });
      setOutcome('Thank you. Moderators will review your report.');
    } catch (caught) {
      if (problemCode(caught) === 'ALREADY_EXISTS') {
        setOutcome('You have already reported this. Your report has already been received.');
      } else {
        setError(Object.values(fieldErrors(caught))[0] ?? errorMessage(caught));
      }
    } finally {
      setBusy(false);
    }
  }

  if (outcome) return <Status>{outcome}</Status>;
  if (!open) return <Button variant="ghost" label={label} accessibilityLabel={accessibilityLabel} onPress={show} />;

  return (
    <View style={styles.form}>
      <Text accessibilityRole="header" style={ui.label}>{`Report this ${targetType}`}</Text>
      <Body muted>Why are you reporting it?</Body>
      <View style={ui.row}>
        {REASONS.map((item) => (
          <Button key={item.value} label={item.label} variant={reason === item.value ? 'primary' : 'outline'}
            selected={reason === item.value} style={styles.reason}
            onPress={() => {
              setReason(item.value);
              setInvalid(null);
            }} />
        ))}
      </View>
      <Text style={ui.label}>Details (optional)</Text>
      <TextInput accessibilityLabel="Report details" multiline value={comment} onChangeText={setComment}
        style={[ui.input, styles.details]} />
      <Body muted>{`${lengthOf(comment)}/${REPORT_COMMENT_MAX} characters`}</Body>
      {invalid && <Text style={ui.fieldError}>{invalid}</Text>}
      {error && <Alert>{error}</Alert>}
      <View style={ui.row}>
        <Button label={busy ? 'Sending…' : 'Send report'} disabled={busy} onPress={submit} />
        <Button variant="ghost" label="Cancel" accessibilityLabel="Cancel report" disabled={busy} onPress={() => setOpen(false)} />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  form: {
    gap: theme.spacing.small, padding: theme.spacing.medium, borderRadius: 12,
    borderWidth: 1, borderColor: theme.colors.border,
  },
  reason: { minHeight: 36, paddingHorizontal: 12 },
  details: { minHeight: 88, textAlignVertical: 'top' },
});
