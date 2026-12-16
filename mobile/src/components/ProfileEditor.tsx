import { useState } from 'react';
import { Text, TextInput, View } from 'react-native';
import { errorMessage, fieldErrors } from '../api/client';
import { getCategories } from '../api/endpoints';
import type { CurrentUser, ExperienceLevel, InterestInput, UpdateProfileRequest } from '../api/types';
import { useAuth } from '../auth/AuthProvider';
import { Alert, Body, Button, Loading, Section, styles } from './ui';
import { useLoad } from './useLoad';

const levels: ExperienceLevel[] = ['beginner', 'intermediate', 'advanced'];

export function ProfileEditor({ user, close }: { user: CurrentUser; close: () => void }) {
  const { saveProfile } = useAuth();
  const categories = useLoad(user.id, getCategories);
  const [displayName, setDisplayName] = useState(user.displayName);
  const [bio, setBio] = useState(user.bio ?? '');
  const [interests, setInterests] = useState<InterestInput[]>(user.interests.map(({ categoryId, experienceLevel }) => ({
    categoryId, experienceLevel,
  })));
  const [changedInterests, setChangedInterests] = useState(false);
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);

  function chooseLevel(categoryId: string, selected: ExperienceLevel) {
    const previous = interests.find((interest) => interest.categoryId === categoryId);
    const remaining = interests.filter((interest) => interest.categoryId !== categoryId);
    setInterests(previous?.experienceLevel === selected ? remaining : [...remaining, { categoryId, experienceLevel: selected }]);
    setChangedInterests(true);
  }

  async function submit() {
    if (busy) return;
    if (!displayName.trim()) {
      setErrors({ displayName: 'Enter your display name.' });
      return;
    }
    setErrors({});
    setError(null);
    const updates: UpdateProfileRequest = {};
    if (displayName.trim() !== user.displayName) updates.displayName = displayName.trim();
    if ((bio.trim() || null) !== user.bio) updates.bio = bio.trim() || null;
    if (changedInterests) updates.interests = interests;
    if (Object.keys(updates).length === 0) {
      close();
      return;
    }
    setBusy(true);
    try {
      await saveProfile(updates);
      close();
    } catch (caught) {
      const fields = fieldErrors(caught);
      setErrors(fields);
      if (!fields.displayName && !fields.bio && !fields.interests) setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Section title="Edit profile">
      {error && <Alert>{error}</Alert>}
      <Text style={styles.label}>Display name</Text>
      <TextInput accessibilityLabel="Display name" value={displayName} onChangeText={setDisplayName} maxLength={60} style={styles.input} />
      {errors.displayName && <Text style={styles.fieldError}>{errors.displayName}</Text>}
      <Text style={styles.label}>Bio</Text>
      <TextInput accessibilityLabel="Bio" value={bio} onChangeText={setBio} multiline maxLength={500} style={styles.input} />
      {errors.bio && <Text style={styles.fieldError}>{errors.bio}</Text>}
      <Text style={styles.label}>Interests</Text>
      {errors.interests && <Text style={styles.fieldError}>{errors.interests}</Text>}
      {!categories.value && <Loading label="Loading categories…" />}
      {categories.value?.kind === 'error' && (
        <View>
          <Alert>{categories.value.message}</Alert>
          <Button label="Retry categories" onPress={categories.reload} variant="outline" />
        </View>
      )}
      {categories.value?.kind === 'ok' && (
        <>
          <Body muted>Select an experience level. Tap it again to remove the interest.</Body>
          {categories.value.data.items.map((category) => {
            const current = interests.find((interest) => interest.categoryId === category.id)?.experienceLevel;
            return (
              <View key={category.id}>
                <Body>{category.name}</Body>
                <View style={{ ...styles.row, flexWrap: 'wrap' }}>
                  {levels.map((level) => (
                    <Button key={level} label={level} accessibilityLabel={`${category.name}: ${level}`}
                      variant={current === level ? 'primary' : 'outline'} selected={current === level}
                      disabled={busy || (!current && interests.length >= 20)} onPress={() => chooseLevel(category.id, level)} />
                  ))}
                </View>
              </View>
            );
          })}
        </>
      )}
      <Button label={busy ? 'Saving…' : 'Save profile'} disabled={busy} onPress={submit} />
      <Button label="Cancel" variant="outline" disabled={busy} onPress={close} />
    </Section>
  );
}
