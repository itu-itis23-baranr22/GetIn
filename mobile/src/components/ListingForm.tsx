import * as Location from 'expo-location';
import { useEffect, useState, type ReactNode } from 'react';
import { StyleSheet, Text, TextInput, View, type TextInputProps } from 'react-native';
import MapView, { Marker } from 'react-native-maps';
import { getCategories, getUniversities } from '../api/endpoints';
import type { Category } from '../api/types';
import { DIFFICULTIES } from '../discover';
import {
  ADDRESS_MAX,
  AUDIENCE_LABEL,
  JOIN_MODE_LABEL,
  type FormAudience,
  type ListingFormErrors,
  type ListingFormValues,
} from '../listing-form';
import { theme } from '../theme';
import { Body, Button, Section, styles as ui } from './ui';

const ISTANBUL = { lat: 41.0082, lng: 28.9784 };

function Field({ label, error, hint, children }: { label: string; error?: string; hint?: string; children: ReactNode }) {
  return (
    <View style={styles.field}>
      <Text style={ui.label}>{label}</Text>
      {children}
      {hint && !error && <Text style={styles.hint}>{hint}</Text>}
      {error && <Text style={ui.fieldError}>{error}</Text>}
    </View>
  );
}

function Input({ label, error, ...props }: TextInputProps & { label: string; error?: string }) {
  return (
    <TextInput
      accessibilityLabel={label}
      placeholderTextColor={theme.colors.muted}
      style={[ui.input, props.multiline && styles.multiline, error ? styles.invalid : null]}
      {...props}
    />
  );
}

function Choice({ label, selected, onPress }: { label: string; selected: boolean; onPress: () => void }) {
  return <Button label={label} variant={selected ? 'primary' : 'outline'} selected={selected} onPress={onPress} style={styles.chip} />;
}

/** Buluşma noktası: cihaz konumu ya da haritaya uzun basma; adres metni ayrıca yazılır. */
function MeetingPoint({ point, onChange, error }: {
  point: ListingFormValues['point'];
  onChange: (point: { lat: number; lng: number }) => void;
  error?: string;
}) {
  const [locating, setLocating] = useState(false);
  const [denied, setDenied] = useState(false);

  async function locateDevice() {
    setLocating(true);
    setDenied(false);
    try {
      const permission = await Location.requestForegroundPermissionsAsync();
      if (permission.status !== 'granted') throw new Error('denied');
      const position = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.High });
      onChange({ lat: position.coords.latitude, lng: position.coords.longitude });
    } catch {
      setDenied(true);
    } finally {
      setLocating(false);
    }
  }

  const center = point ?? ISTANBUL;
  return (
    <Field label="Meeting point on the map" error={error}>
      <MapView
        accessibilityLabel="Meeting point map"
        style={styles.map}
        initialRegion={{ latitude: center.lat, longitude: center.lng, latitudeDelta: 0.05, longitudeDelta: 0.05 }}
        onLongPress={(event) => {
          const { latitude, longitude } = event.nativeEvent.coordinate;
          onChange({ lat: latitude, lng: longitude });
        }}
      >
        {point && <Marker coordinate={{ latitude: point.lat, longitude: point.lng }} title="Meeting point" pinColor={theme.colors.accent} />}
      </MapView>
      <View style={ui.row}>
        <Button variant="outline" label={locating ? 'Locating…' : 'Use my location'} disabled={locating} onPress={() => void locateDevice()} />
        {point && <Text style={styles.hint}>{`${point.lat.toFixed(5)}, ${point.lng.toFixed(5)}`}</Text>}
      </View>
      <Text style={styles.hint}>
        {denied ? 'Location is off. Long-press the map to place the pin.' : 'Or long-press the map to place the pin. Only approved participants see it.'}
      </Text>
    </Field>
  );
}

/**
 * İlan formu (US-09, US-10). Değerler ve hatalar üst bileşende tutulur; doğrulama `listing-form.ts`.
 * `aboveFields`, doğal dil kutusu (#50) gibi formun başına eklenecek içerik içindir.
 */
export function ListingForm({ values, errors, onChange, aboveFields, minParticipantsLocked = false }: {
  values: ListingFormValues;
  errors: ListingFormErrors;
  onChange: (patch: Partial<ListingFormValues>) => void;
  aboveFields?: ReactNode;
  minParticipantsLocked?: boolean;
}) {
  const [categories, setCategories] = useState<Category[]>([]);
  const [universities, setUniversities] = useState<{ id: string; name: string }[]>([]);

  useEffect(() => {
    let active = true;
    getCategories().then((list) => active && setCategories(list.items)).catch(() => undefined);
    getUniversities().then((list) => active && setUniversities(list.items)).catch(() => undefined);
    return () => {
      active = false;
    };
  }, []);

  return (
    <>
      {aboveFields}
      <Section title="What">
        <Field label="Title" error={errors.title}>
          <Input label="Title" error={errors.title} value={values.title} onChangeText={(title) => onChange({ title })} />
        </Field>
        <Field label="Category" error={errors.categoryId}>
          <View style={ui.row}>
            {categories.map((category) => (
              <Choice key={category.id} label={category.name} selected={values.categoryId === category.id}
                onPress={() => onChange({ categoryId: category.id })} />
            ))}
          </View>
        </Field>
        <Field label="Description" error={errors.description}>
          <Input label="Description" error={errors.description} multiline value={values.description}
            onChangeText={(description) => onChange({ description })} />
        </Field>
        <Field label="Difficulty" error={errors.difficulty}>
          <View style={ui.row}>
            {DIFFICULTIES.map((item) => (
              <Choice key={item.value} label={item.label} selected={values.difficulty === item.value}
                onPress={() => onChange({ difficulty: item.value })} />
            ))}
          </View>
        </Field>
        <Field label="Requirements (optional)" error={errors.requirements} hint="What should people bring or know?">
          <Input label="Requirements (optional)" error={errors.requirements} multiline value={values.requirements}
            onChangeText={(requirements) => onChange({ requirements })} />
        </Field>
      </Section>

      <Section title="When">
        <View style={styles.pair}>
          <View style={styles.half}>
            <Field label="Date" error={errors.date} hint="YYYY-MM-DD">
              <Input label="Date" error={errors.date} placeholder="2026-12-20" value={values.date}
                onChangeText={(date) => onChange({ date })} keyboardType="numbers-and-punctuation" />
            </Field>
          </View>
          <View style={styles.half}>
            <Field label="Start time" error={errors.time} hint="HH:MM, Istanbul time">
              <Input label="Start time" error={errors.time} placeholder="09:00" value={values.time}
                onChangeText={(time) => onChange({ time })} keyboardType="numbers-and-punctuation" />
            </Field>
          </View>
        </View>
        <Field label="Duration (minutes)" error={errors.durationMinutes}>
          <Input label="Duration (minutes)" error={errors.durationMinutes} keyboardType="number-pad"
            value={values.durationMinutes} onChangeText={(durationMinutes) => onChange({ durationMinutes })} />
        </Field>
      </Section>

      <Section title="Where">
        <MeetingPoint point={values.point} error={errors.point} onChange={(point) => onChange({ point })} />
        <Field label="Meeting point description" error={errors.address} hint={`Up to ${ADDRESS_MAX} characters, e.g. "Main gate, next to the café".`}>
          <Input label="Meeting point description" error={errors.address} value={values.address}
            onChangeText={(address) => onChange({ address })} />
        </Field>
      </Section>

      <Section title="Who and how much">
        <Field label="Capacity (including you)" error={errors.capacity}>
          <Input label="Capacity (including you)" error={errors.capacity} keyboardType="number-pad"
            value={values.capacity} onChangeText={(capacity) => onChange({ capacity })} />
        </Field>
        <Field
          label="Minimum participants (optional)"
          error={errors.minParticipants}
          hint={
            minParticipantsLocked
              ? 'Cannot be changed less than 3 hours before the start.'
              : 'If fewer people have joined 3 hours before the start, the activity is cancelled automatically.'
          }
        >
          <Input
            label="Minimum participants (optional)"
            error={errors.minParticipants}
            editable={!minParticipantsLocked}
            keyboardType="number-pad"
            placeholder="No minimum"
            value={values.minParticipants}
            onChangeText={(minParticipants) => onChange({ minParticipants })}
          />
        </Field>
        <Field label="Cost per person" error={errors.costAmount}>
          <View style={ui.row}>
            <Choice label="Free" selected={values.costType === 'free'} onPress={() => onChange({ costType: 'free', costAmount: '' })} />
            <Choice label="Estimated cost" selected={values.costType === 'estimated'} onPress={() => onChange({ costType: 'estimated' })} />
          </View>
          {values.costType === 'estimated' && (
            <Input label="Estimated cost per person (TRY)" error={errors.costAmount} keyboardType="decimal-pad"
              value={values.costAmount} onChangeText={(costAmount) => onChange({ costAmount })} />
          )}
        </Field>
        <Field label="Joining" error={errors.joinMode}>
          <View style={ui.row}>
            {(Object.keys(JOIN_MODE_LABEL) as (keyof typeof JOIN_MODE_LABEL)[]).map((mode) => (
              <Choice key={mode} label={JOIN_MODE_LABEL[mode]} selected={values.joinMode === mode} onPress={() => onChange({ joinMode: mode })} />
            ))}
          </View>
        </Field>
        <Field label="Who can join" error={errors.audience ?? errors.universityId}>
          <View style={ui.row}>
            {(Object.keys(AUDIENCE_LABEL) as FormAudience[]).map((audience) => (
              <Choice key={audience} label={AUDIENCE_LABEL[audience]} selected={values.audience === audience}
                onPress={() => onChange({ audience })} />
            ))}
          </View>
          {values.audience === 'one_university' && (
            universities.length === 0 ? <Body muted>Loading universities…</Body> : (
              <View style={ui.row}>
                {universities.map((university) => (
                  <Choice key={university.id} label={university.name} selected={values.universityId === university.id}
                    onPress={() => onChange({ universityId: university.id })} />
                ))}
              </View>
            )
          )}
        </Field>
      </Section>
    </>
  );
}

const styles = StyleSheet.create({
  field: { gap: 6 },
  hint: { color: theme.colors.muted, fontSize: theme.typography.label },
  multiline: { minHeight: 96, textAlignVertical: 'top' },
  invalid: { borderColor: theme.colors.accent },
  chip: { minHeight: 36, paddingHorizontal: 12 },
  map: { height: 220, borderRadius: 12, overflow: 'hidden' },
  pair: { flexDirection: 'row', gap: theme.spacing.small },
  half: { flex: 1 },
});
