import { useState } from 'react';
import { Pressable, StyleSheet, Text, TextInput, View } from 'react-native';
import { errorMessage, fieldErrors, problemCode } from '../api/client';
import {
  DISPUTE_MAX,
  DISPUTE_MIN,
  disputeNoShow,
  getAttendance,
  getRatingTasks,
  markAttendance,
  rateAttendee,
} from '../api/endpoints';
import type { AttendanceStatus, ListingDetail, RatingTasks } from '../api/types';
import { formatDateTime } from '../format';
import { theme } from '../theme';
import { Person } from './Person';
import { Alert, Body, Button, Loading, Section, Status, styles as ui } from './ui';
import { useLoad } from './useLoad';

// ───────── yoklama (US-39) ─────────

type Mark = Exclude<AttendanceStatus, 'unmarked'>;

function AttendancePanel({ listingId }: { listingId: string }) {
  const attendance = useLoad(listingId, () => getAttendance(listingId));
  const [marks, setMarks] = useState<Record<string, Mark>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  if (!attendance.value) return <Loading label="Loading attendance…" />;
  if (attendance.value.kind === 'error') {
    return (
      <Section title="Attendance">
        <Alert>{attendance.value.message}</Alert>
      </Section>
    );
  }
  const data = attendance.value.data;
  if (data.entries.length === 0) {
    return (
      <Section title="Attendance">
        <Body muted>Nobody had joined this activity.</Body>
      </Section>
    );
  }

  const changed = data.entries.filter(
    (entry) => marks[entry.user.id] !== undefined && marks[entry.user.id] !== entry.status,
  );

  async function save() {
    if (busy || changed.length === 0) return;
    setBusy(true);
    setError(null);
    setSaved(false);
    try {
      const next = await markAttendance(
        listingId,
        changed.map((entry) => ({ userId: entry.user.id, status: marks[entry.user.id]! })),
      );
      attendance.set({ kind: 'ok', data: next });
      setMarks({});
      setSaved(true);
    } catch (caught) {
      setError(errorMessage(caught));
      // Pencere bu arada kapandıysa güncel (kesinleşmiş) hâli göster.
      if (problemCode(caught) === 'ATTENDANCE_WINDOW_CLOSED') attendance.reload();
    } finally {
      setBusy(false);
    }
  }

  return (
    <Section title="Attendance">
      {error && <Alert>{error}</Alert>}
      {saved && <Status>Attendance saved.</Status>}
      <Body muted>
        {data.finalized
          ? 'Attendance is final.'
          : `Mark who came until ${formatDateTime(data.windowClosesAt)}. People you do not mark count as attended. A no-show is told and can dispute it.`}
      </Body>
      {data.entries.map((entry) => {
        const status = marks[entry.user.id] ?? entry.status;
        return (
          <View key={entry.user.id} style={styles.entry}>
            <Person user={entry.user} />
            {data.finalized ? (
              <Body muted>{entry.status === 'no_show' ? 'No-show' : 'Attended'}</Body>
            ) : (
              <View accessibilityRole="radiogroup" accessibilityLabel={`Attendance of ${entry.user.displayName}`} style={ui.row}>
                {(['attended', 'no_show'] as const).map((value) => (
                  <Button
                    key={value}
                    label={value === 'attended' ? 'Attended' : 'No-show'}
                    accessibilityLabel={`${entry.user.displayName}: ${value === 'attended' ? 'attended' : 'no-show'}`}
                    variant={status === value ? 'primary' : 'outline'}
                    selected={status === value}
                    disabled={busy}
                    onPress={() => {
                      setSaved(false);
                      setMarks((previous) => ({ ...previous, [entry.user.id]: value }));
                    }}
                  />
                ))}
              </View>
            )}
          </View>
        );
      })}
      {!data.finalized && (
        <Button label={busy ? 'Saving…' : 'Save attendance'} disabled={busy || changed.length === 0} onPress={save} />
      )}
    </Section>
  );
}

// ───────── no-show itirazı (US-45) ─────────

function DisputeForm({ listingId, markedNoShow }: { listingId: string; markedNoShow: boolean }) {
  const [open, setOpen] = useState(markedNoShow);
  const [text, setText] = useState('');
  const [fieldError, setFieldError] = useState<string | undefined>();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<string | null>(null);

  if (done) return <Status>{done}</Status>;
  if (!open) {
    return <Button variant="ghost" label="Marked as a no-show by mistake?" onPress={() => setOpen(true)} />;
  }

  async function submit() {
    const explanation = text.trim();
    if (explanation.length < DISPUTE_MIN || explanation.length > DISPUTE_MAX) {
      setFieldError(`Write between ${DISPUTE_MIN} and ${DISPUTE_MAX} characters.`);
      return;
    }
    setBusy(true);
    setFieldError(undefined);
    setError(null);
    try {
      await disputeNoShow(listingId, explanation);
      setDone('Your dispute was sent to the moderators. You will be notified of their decision.');
    } catch (caught) {
      const fields = fieldErrors(caught);
      if (fields.explanation) setFieldError(fields.explanation);
      else if (problemCode(caught) === 'DISPUTE_ALREADY_EXISTS') setDone(errorMessage(caught));
      else setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <View style={styles.form}>
      {markedNoShow && (
        <Body>
          The organizer marked you as a no-show, so you cannot rate or be rated for this activity.
          If you were there, tell the moderators what happened.
        </Body>
      )}
      {error && <Alert>{error}</Alert>}
      <Text nativeID="dispute-label" style={ui.label}>Dispute the no-show marking</Text>
      <TextInput
        accessibilityLabel="Dispute the no-show marking"
        accessibilityLabelledBy="dispute-label"
        multiline
        numberOfLines={4}
        maxLength={DISPUTE_MAX}
        value={text}
        onChangeText={setText}
        style={[ui.input, styles.textarea]}
        placeholderTextColor={theme.colors.muted}
      />
      <Body muted>{`${text.trim().length} / ${DISPUTE_MAX} characters.`}</Body>
      {fieldError && <Text style={ui.fieldError}>{fieldError}</Text>}
      <Button label={busy ? 'Sending…' : 'Send dispute'} disabled={busy} onPress={submit} />
    </View>
  );
}

// ───────── puanlama (US-24) ─────────

function StarPicker({ name, value, disabled, onChange }: {
  name: string;
  value: number;
  disabled: boolean;
  onChange: (stars: number) => void;
}) {
  return (
    <View accessibilityRole="radiogroup" accessibilityLabel={`Stars for ${name}`} style={styles.stars}>
      {[1, 2, 3, 4, 5].map((stars) => (
        <Pressable
          key={stars}
          accessibilityRole="radio"
          accessibilityLabel={`${stars} ${stars === 1 ? 'star' : 'stars'} for ${name}`}
          accessibilityState={{ checked: value === stars, disabled }}
          disabled={disabled}
          hitSlop={6}
          onPress={() => onChange(stars)}
          style={styles.star}
        >
          <Text style={[styles.starGlyph, stars <= value && styles.starOn]}>{stars <= value ? '★' : '☆'}</Text>
        </Pressable>
      ))}
    </View>
  );
}

type Tasks = RatingTasks & { closed: boolean };

function RatingPanel({ listingId, isOrganizer }: { listingId: string; isOrganizer: boolean }) {
  // Pencerenin kapanıp kapanmadığı yanıt geldiği anda hesaplanır (render saf kalsın).
  // Cihaz saati sunucudan ilerideyse sunucunun `windowOpen: true` kararı önceliklidir.
  const tasks = useLoad<Tasks>(listingId, async () => {
    const data = await getRatingTasks(listingId);
    const closed = !data.windowOpen && data.windowClosesAt !== null && Date.parse(data.windowClosesAt) <= Date.now();
    return { ...data, closed };
  });
  const [stars, setStars] = useState<Record<string, number>>({});
  const [busyFor, setBusyFor] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (!tasks.value) return <Loading label="Loading ratings…" />;
  if (tasks.value.kind === 'error') {
    // Katılımcıyken puanlayamıyorsa organizatör onu no-show işaretlemiştir (FR-34.3).
    if (tasks.value.code === 'NOT_AN_ATTENDEE' && !isOrganizer) {
      return (
        <Section title="Ratings">
          <DisputeForm listingId={listingId} markedNoShow />
        </Section>
      );
    }
    return (
      <Section title="Ratings">
        <Alert>{tasks.value.message}</Alert>
      </Section>
    );
  }

  const data = tasks.value.data;
  // Etkinlik gerçekleşmediyse (ör. kimse katılmadı) puanlama yok.
  if (data.windowClosesAt === null) return null;
  const closesAt = formatDateTime(data.windowClosesAt);

  function markRated(userId: string) {
    tasks.set({
      kind: 'ok',
      data: {
        ...data,
        attendees: data.attendees.map((item) => (item.user.id === userId ? { ...item, ratedByMe: true } : item)),
      },
    });
  }

  async function rate(userId: string) {
    const value = stars[userId];
    if (!value || busyFor) return;
    setBusyFor(userId);
    setError(null);
    try {
      await rateAttendee(listingId, userId, value);
      markRated(userId);
    } catch (caught) {
      const code = problemCode(caught);
      if (code === 'ALREADY_RATED') markRated(userId);
      else {
        setError(errorMessage(caught));
        if (code === 'RATING_WINDOW_CLOSED') tasks.reload();
      }
    } finally {
      setBusyFor(null);
    }
  }

  return (
    <Section title="Ratings">
      {error && <Alert>{error}</Alert>}
      {data.closed ? (
        <Body muted>{`The rating window closed on ${closesAt}.`}</Body>
      ) : !data.windowOpen ? (
        <>
          <Body muted>
            {`Rating opens when attendance is final, 24 hours after the activity ends. It stays open until ${closesAt}.`}
          </Body>
          {!isOrganizer && <DisputeForm listingId={listingId} markedNoShow={false} />}
        </>
      ) : data.attendees.length === 0 ? (
        <Body muted>There is nobody else to rate.</Body>
      ) : (
        <>
          <Body muted>
            {`Rate the others with 1 to 5 stars until ${closesAt}. Nobody sees single ratings; they count towards trust scores when the window closes.`}
          </Body>
          {data.attendees.map(({ user, ratedByMe }) => (
            <View key={user.id} style={styles.entry}>
              <Person user={user} />
              {ratedByMe ? (
                <Body muted>✓ Rated</Body>
              ) : (
                <View style={ui.row}>
                  <StarPicker
                    name={user.displayName}
                    value={stars[user.id] ?? 0}
                    disabled={busyFor !== null}
                    onChange={(value) => setStars((previous) => ({ ...previous, [user.id]: value }))}
                  />
                  <Button
                    label={busyFor === user.id ? 'Sending…' : 'Rate'}
                    accessibilityLabel={`Rate ${user.displayName}`}
                    disabled={!stars[user.id] || busyFor !== null}
                    onPress={() => rate(user.id)}
                  />
                </View>
              )}
            </View>
          ))}
        </>
      )}
    </Section>
  );
}

/**
 * Etkinlik bittikten sonra (US-24, US-39, US-45): organizatör yoklama alır, katılımcılar birbirini
 * puanlar, no-show işaretlenen itiraz eder. Yalnızca organizatör ve onaylı katılımcılar görür.
 */
export function AfterActivity({ listing }: { listing: ListingDetail }) {
  const { role } = listing.viewer;
  if (role !== 'organizer' && role !== 'participant') return null;
  if (listing.status !== 'completed') {
    return (
      <Section title="Ratings">
        <Body muted>Attendance and ratings open after the activity ends.</Body>
      </Section>
    );
  }
  const isOrganizer = role === 'organizer';
  return (
    <View style={styles.panels}>
      {isOrganizer && <AttendancePanel listingId={listing.id} />}
      <RatingPanel listingId={listing.id} isOrganizer={isOrganizer} />
    </View>
  );
}

const styles = StyleSheet.create({
  panels: { gap: theme.spacing.medium },
  entry: { gap: theme.spacing.small, paddingVertical: 6, borderTopWidth: 1, borderTopColor: theme.colors.border },
  form: { gap: theme.spacing.small },
  textarea: { minHeight: 100, textAlignVertical: 'top' },
  stars: { flexDirection: 'row', gap: 2 },
  star: { minWidth: 36, minHeight: 44, alignItems: 'center', justifyContent: 'center' },
  starGlyph: { fontSize: 26, color: theme.colors.muted },
  starOn: { color: theme.colors.accent },
});
