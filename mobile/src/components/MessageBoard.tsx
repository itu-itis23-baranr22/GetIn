import { useState } from 'react';
import { Alert as Popup, StyleSheet, Text, TextInput, View } from 'react-native';
import { errorMessage } from '../api/client';
import { MESSAGE_MAX } from '../api/endpoints';
import type { BoardMessage } from '../api/types';
import { formatDateTime } from '../format';
import { theme } from '../theme';
import { ReportButton } from './ReportButton';
import { Alert, Body, Button, Loading, Section, styles as ui } from './ui';
import { useMessageBoard } from './useMessageBoard';

/** Backend kuralı (MessageCreate): kırpıldıktan sonra 1–1000 karakter (kod noktası). */
function validate(text: string): string | undefined {
  const length = [...text.trim()].length;
  if (length === 0) return 'Write a message first.';
  if (length > MESSAGE_MAX) return `Message must be at most ${MESSAGE_MAX} characters.`;
  return undefined;
}

/**
 * Silme düğmesi görünsün mü (US-37, #164)? Yazar mesajını gönderdikten sonra 3 saat içinde,
 * organizatör her zaman silebilir; süreyi sunucu bildirir. Pano her yoklamada yeniden çizilir.
 */
function canDeleteMessage(message: BoardMessage, viewer: { own: boolean; organizer: boolean }): boolean {
  if (message.deleted) return false;
  if (message.canDelete === undefined) return viewer.own || viewer.organizer;
  return message.canDelete && (!message.deletableUntil || Date.now() < Date.parse(message.deletableUntil));
}

function hiddenText(message: BoardMessage, mine: boolean): string {
  if (message.deletedBy === 'organizer') return 'This message was deleted by the organizer.';
  if (message.deleted) return mine ? 'You deleted this message.' : 'This message was deleted.';
  if (message.moderationStatus === 'under_review') return 'This message is being reviewed by the moderators.';
  return 'This message was removed.';
}

/**
 * Etkinliğin mesaj panosu (US-23, US-37): organizatör ve onaylı katılımcılar yazar; herkes kendi
 * mesajını 3 saat içinde, organizatör her mesajı silebilir (#164). Silmeden önce onay istenir; silinen mesajın
 * metni gider, yerinde izi kalır. Yeni mesajlar 8 sn'de bir yoklanır.
 */
export function MessageBoard({ listingId, myId, isOrganizer }: { listingId: string; myId: string; isOrganizer: boolean }) {
  const board = useMessageBoard(listingId, myId);
  const [text, setText] = useState('');
  const [fieldError, setFieldError] = useState<string | undefined>();
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [deleting, setDeleting] = useState<string | null>(null);

  const { state } = board;
  if (state.phase === 'loading') return <Loading label="Loading messages…" />;
  if (state.phase === 'denied') {
    return (
      <Section title="Message board">
        {state.reason ? (
          <Alert>{state.reason}</Alert>
        ) : (
          <Body muted>Only the organizer and approved participants can see the message board.</Body>
        )}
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
      setError(errorMessage(caught));
    } finally {
      setDeleting(null);
    }
  }

  /** Silme geri alınamaz: önce telefonun kendi onay penceresi açılır. */
  function confirmRemove(message: BoardMessage, mine: boolean) {
    Popup.alert(
      mine ? 'Delete your message?' : `Delete this message from ${message.author?.displayName ?? 'a deleted account'}?`,
      `The text is removed for everyone on this board and cannot be brought back. A note stays in its place${mine ? '.' : ' that says the organizer deleted it.'}`,
      [
        { text: 'Keep it', style: 'cancel' },
        { text: 'Delete', style: 'destructive', onPress: () => void remove(message) },
      ],
      { cancelable: true },
    );
  }

  return (
    <Section title="Message board">
      {state.pollError && <Body muted>{`Could not refresh messages: ${state.pollError}`}</Body>}
      {error && <Alert>{error}</Alert>}
      {state.messages.length === 0 ? (
        <Body muted>No messages yet. Coordinate the details here.</Body>
      ) : state.messages.map((message) => {
        const mine = message.author?.id === myId;
        return (
          <View key={message.id} style={styles.message}>
            <Text style={styles.author}>
              {`${message.author ? (mine ? 'You' : message.author.displayName) : 'Deleted account'} · ${formatDateTime(message.createdAt)}`}
            </Text>
            {message.body === null ? <Body muted>{hiddenText(message, mine)}</Body> : <Body>{message.body}</Body>}
            {message.body !== null && canDeleteMessage(message, { own: mine, organizer: isOrganizer }) && (
              <Button variant="ghost" label={deleting === message.id ? 'Deleting…' : 'Delete'}
                accessibilityLabel={`Delete message: ${message.body}`} disabled={deleting !== null}
                onPress={() => confirmRemove(message, mine)} />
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
