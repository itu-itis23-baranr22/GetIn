import { useState } from 'react';
import { Text, TextInput } from 'react-native';
import { errorMessage } from '../api/client';
import { parseDescription } from '../api/endpoints';
import { PARSE_TEXT_MAX, PARSE_TEXT_MIN, unfilledSummary, type ListingDraft } from '../listing-draft';
import { theme } from '../theme';
import { Alert, Body, Button, Section, Status, styles as ui } from './ui';

/**
 * Doğal dil kutusu (US-27): organizatör etkinliği birkaç cümleyle anlatır, form doldurulur.
 * Hiçbir şey kaydedilmez; yapay zekâ yoksa (503) ya da günlük sınır dolduysa (429) form elle doldurulur.
 */
export function DescribeBox({ onDraft }: { onDraft: (draft: ListingDraft) => void }) {
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<string | null>(null);

  async function fill() {
    const trimmed = text.trim();
    if (trimmed.length < PARSE_TEXT_MIN || trimmed.length > PARSE_TEXT_MAX) {
      setError(`Write ${PARSE_TEXT_MIN}–${PARSE_TEXT_MAX} characters.`);
      setResult(null);
      return;
    }
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const draft = await parseDescription(trimmed);
      onDraft(draft);
      const missing = unfilledSummary(draft);
      setResult(missing
        ? `Form filled. Check it, then add what is missing: ${missing}. Place the meeting point pin on the map.`
        : 'Form filled. Check it and place the meeting point pin on the map.');
    } catch (caught) {
      setError(`${errorMessage(caught)} You can still fill in the form yourself.`);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Section title="Describe it in your own words">
      <Body muted>For example: “Saturday 9am easy hike in Belgrad Forest, 6 people, free.” Nothing is published until you press Publish.</Body>
      <TextInput
        accessibilityLabel="Describe your activity"
        multiline
        value={text}
        onChangeText={setText}
        placeholderTextColor={theme.colors.muted}
        style={[ui.input, { minHeight: 96, textAlignVertical: 'top' }]}
      />
      <Text style={{ color: theme.colors.muted, fontSize: theme.typography.label }}>{`${text.trim().length}/${PARSE_TEXT_MAX}`}</Text>
      {error && <Alert>{error}</Alert>}
      {result && <Status>{result}</Status>}
      <Button variant="outline" label={busy ? 'Filling the form…' : 'Fill the form'} disabled={busy} onPress={fill} />
    </Section>
  );
}
