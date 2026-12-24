import { useEffect, useState } from 'react';
import { StyleSheet, Text, TextInput, View } from 'react-native';
import { errorMessage, problemCode } from '../api/client';
import { MESSAGE_MAX } from '../api/endpoints';
import type { BoardMessage } from '../api/types';
import { formatDateTime } from '../format';
import { theme } from '../theme';
import { ReportButton } from './ReportButton';
import { Alert, Body, Button, Loading, Section, styles as ui } from './ui';
import { isDeletable, nextDeleteDeadline, useMessageBoard } from './useMessageBoard';

/** setTimeout'un kabul ettiği en uzun bekleme (~24,8 gün); daha uzunsa parça parça beklenir. */
const MAX_TIMER_MS = 2 ** 31 - 1;

/** Backend kuralı (MessageCreate): kırpıldıktan sonra 1–1000 karakter (kod noktası). */
function validate(text: string): string | undefined {
  const length = [...text.trim()].length;
  if (length === 0) return 'Write a message first.';
  if (length > MESSAGE_MAX) return `Message must be at most ${MESSAGE_MAX} characters.`;
  return undefined;
}

function hiddenText(message: BoardMessage): string {
  if (message.moderationStatus === 'under_review') return 'This message is being reviewed by the moderators.';
  return 'This message was removed.';
}

/**
 * Etkinliğin mesaj panosu (US-23, US-37): organizatör ve onaylı katılımcılar yazar; silme yetkisi
 * ve süresi sunucudan gelir (`canDelete`, `deletableUntil`, #164). Yeni mesajlar 8 sn'de bir yoklanır.
 */
export function MessageBoard({ listingId, myId }: { listingId: string; myId: string }) {
  const board = useMessageBoard(listingId);
  const [text, setText] = useState('');
  const [fieldError, setFieldError] = useState<string | undefined>();
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [deleting, setDeleting] = useState<string | null>(null);
  const [now, setNow] = useState(() => Date.now());
  const [windowPassed, setWindowPassed] = useState<ReadonlySet<string>>(() => new Set());

  const { state } = board;
  const loaded = state.phase === 'ready' ? state.messages : null;

  // #164: silme süresi ekran açıkken dolarsa düğme kendiliğinden kalksın.
  useEffect(() => {
    if (!loaded) return;
    const deadline = nextDeleteDeadline(loaded, now);
    if (deadline === null) return;
    const wait = Math.min(Math.max(deadline - Date.now(), 0), MAX_TIMER_MS);
    const timer = setTimeout(() => setNow(Date.now()), wait);
    return () => clearTimeout(timer);
  }, [loaded, now]);

  if (state.phase === 'loading') return <Loading label="Loading messages…" />;
  if (state.phase === 'denied') {
    return (
      <Section title="Message board">
        <Body muted>Only the organizer and approved participants can see the message board.</Body>
      </Section>
    );
  }
  if (state.phase === 'failed') {
    return (
      <Section title="Message board">
        <Alert>{state.error}</Alert>
        <Button variant="outline" label="Try again" onPress={board.retry} />
      </Section>
    );
  }

  async function send() {
    const invalid = validate(text);
    setFieldError(invalid);
    setError(null);
    if (invalid || sending) return;
    setSending(true);
    try {
      await board.send(text.trim());
      setText('');
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setSending(false);
    }
  }

  async function remove(message: BoardMessage) {
    if (deleting) return;
    setDeleting(message.id);
    setError(null);
    try {
      await board.remove(message);
    } catch (caught) {
      if (problemCode(caught) === 'DELETE_WINDOW_PASSED') {
        setWindowPassed((previous) => new Set(previous).add(message.id));
      }
      setError(errorMessage(caught));
    } finally {
      setDeleting(null);
    }
  }

  return (
    <Section title="Message board">
      {state.pollError && <Body muted>{`Could not refresh messages: ${state.pollError}`}</Body>}
      {error && <Alert>{error}</Alert>}
      {state.messages.length === 0 ? (
        <Body muted>No messages yet. Coordinate the details here.</Body>
      ) : state.messages.map((message) => {
        const mine = message.author?.id === myId;
        const canRemove = isDeletable(message, now) && !windowPassed.has(message.id);
        return (
          <View key={message.id} style={styles.message}>
            <Text style={styles.author}>
              {`${message.author ? (mine ? 'You' : message.author.displayName) : 'Deleted account'} · ${formatDateTime(message.createdAt)}`}
            </Text>
            {message.body === null ? <Body muted>{hiddenText(message)}</Body> : <Body>{message.body}</Body>}
            {canRemove && message.body !== null && (
              <Button variant="ghost" label={deleting === message.id ? 'Deleting…' : 'Delete'}
                accessibilityLabel={`Delete message: ${message.body}`} disabled={deleting !== null}
                onPress={() => remove(message)} />
            )}
            {!mine && message.body !== null && (
              <ReportButton targetType="message" targetId={message.id} label="Report"
                accessibilityLabel={`Report message: ${message.body}`} />
            )}
          </View>
        );
      })}
      <View style={styles.composer}>
        <TextInput
          accessibilityLabel="New message"
          multiline
          value={text}
          onChangeText={setText}
          style={[ui.input, styles.input]}
        />
        <Button label={sending ? 'Sending…' : 'Send'} disabled={sending} onPress={send} />
      </View>
      {fieldError && <Text style={ui.fieldError}>{fieldError}</Text>}
    </Section>
  );
}

const styles = StyleSheet.create({
  message: { gap: 2, paddingVertical: 8, borderTopWidth: 1, borderTopColor: theme.colors.border },
  author: { color: theme.colors.muted, fontSize: theme.typography.label },
  composer: { flexDirection: 'row', alignItems: 'flex-start', gap: theme.spacing.small },
  input: { flex: 1, minHeight: 64, maxHeight: 128, textAlignVertical: 'top' },
});
