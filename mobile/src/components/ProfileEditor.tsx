import * as ImagePicker from 'expo-image-picker';
import { useState } from 'react';
import { StyleSheet, Text, TextInput, View } from 'react-native';
import { errorMessage, fieldErrors } from '../api/client';
import {
  deletePhoto,
  getCategories,
  PHOTO_MAX_BYTES,
  uploadPhoto,
  type PhotoAssetInput,
} from '../api/endpoints';
import type { CurrentUser, ExperienceLevel, InterestInput, UpdateProfileRequest } from '../api/types';
import { useAuth } from '../auth/AuthProvider';
import { theme } from '../theme';
import { Avatar } from './Person';
import { Alert, Body, Button, Loading, Section, Status, styles } from './ui';
import { useLoad } from './useLoad';

const levels: ExperienceLevel[] = ['beginner', 'intermediate', 'advanced'];

type PhotoChange =
  | { kind: 'keep' }
  | { kind: 'upload'; asset: PhotoAssetInput }
  | { kind: 'remove' };

function validatePickedAsset(asset: ImagePicker.ImagePickerAsset): string | null {
  const mime = asset.mimeType?.toLowerCase();
  const nameOrUri = (asset.fileName ?? asset.uri).toLowerCase();
  const validType = mime
    ? mime === 'image/jpeg' || mime === 'image/jpg' || mime === 'image/png'
    : /\.(jpe?g|png)(\?.*)?$/.test(nameOrUri);
  if (!validType) return 'Choose a JPG or PNG image.';
  if (typeof asset.fileSize === 'number' && asset.fileSize > PHOTO_MAX_BYTES) {
    return 'Photo must be 5 MB or smaller.';
  }
  return null;
}

export function ProfileEditor({ user, close }: { user: CurrentUser; close: () => void }) {
  const { saveProfile, updateUser } = useAuth();
  const categories = useLoad(user.id, getCategories);
  const [displayName, setDisplayName] = useState(user.displayName);
  const [bio, setBio] = useState(user.bio ?? '');
  const [interests, setInterests] = useState<InterestInput[]>(user.interests.map(({ categoryId, experienceLevel }) => ({
    categoryId, experienceLevel,
  })));
  const [changedInterests, setChangedInterests] = useState(false);
  const [photo, setPhoto] = useState<PhotoChange>({ kind: 'keep' });
  const [photoError, setPhotoError] = useState<string | null>(null);
  const [savedNote, setSavedNote] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);

  function chooseLevel(categoryId: string, selected: ExperienceLevel) {
    const previous = interests.find((interest) => interest.categoryId === categoryId);
    const remaining = interests.filter((interest) => interest.categoryId !== categoryId);
    setInterests(previous?.experienceLevel === selected ? remaining : [...remaining, { categoryId, experienceLevel: selected }]);
    setChangedInterests(true);
  }

  async function pickPhoto(source: 'gallery' | 'camera') {
    setPhotoError(null);
    setSavedNote(null);
    try {
      const permission = source === 'gallery'
        ? await ImagePicker.requestMediaLibraryPermissionsAsync()
        : await ImagePicker.requestCameraPermissionsAsync();
      if (!permission.granted) {
        setPhotoError(
          source === 'gallery'
            ? 'Photo library permission is needed to choose a profile photo.'
            : 'Camera permission is needed to take a profile photo.',
        );
        return;
      }
      const options: ImagePicker.ImagePickerOptions = {
        mediaTypes: ['images'],
        allowsEditing: true,
        aspect: [1, 1],
        quality: 0.9,
      };
      const result = source === 'gallery'
        ? await ImagePicker.launchImageLibraryAsync(options)
        : await ImagePicker.launchCameraAsync(options);
      if (result.canceled || !result.assets?.[0]) return;
      const picked = result.assets[0];
      const invalid = validatePickedAsset(picked);
      if (invalid) {
        setPhotoError(invalid);
        return;
      }
      setPhoto({
        kind: 'upload',
        asset: { uri: picked.uri, mimeType: picked.mimeType, fileName: picked.fileName },
      });
    } catch {
      setPhotoError('Could not open the image picker. Try again.');
    }
  }

  async function submit() {
    if (busy) return;
    if (!displayName.trim()) {
      setErrors({ displayName: 'Enter your display name.' });
      return;
    }
    setErrors({});
    setError(null);
    setPhotoError(null);
    setSavedNote(null);
    const updates: UpdateProfileRequest = {};
    if (displayName.trim() !== user.displayName) updates.displayName = displayName.trim();
    if ((bio.trim() || null) !== user.bio) updates.bio = bio.trim() || null;
    if (changedInterests) updates.interests = interests;
    const hasDetails = Object.keys(updates).length > 0;
    if (!hasDetails && photo.kind === 'keep') {
      close();
      return;
    }

    setBusy(true);
    let detailsSaved = false;
    let detailsFailed = false;
    let photoSaved = false;
    let photoFailed = false;

    try {
      if (hasDetails) {
        try {
          await saveProfile(updates);
          setChangedInterests(false);
          detailsSaved = true;
        } catch (caught) {
          detailsFailed = true;
          const fields = fieldErrors(caught);
          setErrors(fields);
          if (!fields.displayName && !fields.bio && !fields.interests) setError(errorMessage(caught));
        }
      }

      if (photo.kind !== 'keep') {
        try {
          if (photo.kind === 'upload') {
            const saved = await uploadPhoto(photo.asset);
            updateUser((prev) => (prev.id === saved.id ? { ...prev, photoUrl: saved.photoUrl } : prev));
          } else {
            await deletePhoto();
            updateUser((prev) => (prev.id === user.id ? { ...prev, photoUrl: null } : prev));
          }
          setPhoto({ kind: 'keep' });
          photoSaved = true;
        } catch (caught) {
          photoFailed = true;
          setPhotoError(fieldErrors(caught).file ?? errorMessage(caught));
        }
      }

      if (!detailsFailed && !photoFailed) {
        close();
        return;
      }
      if (photoSaved && detailsFailed) {
        setSavedNote('Your photo was saved. Your other changes were not saved: fix them and save again.');
      } else if (detailsSaved && photoFailed) {
        setSavedNote('Your profile details were saved. Your photo was not saved: see the message under the photo.');
      }
    } finally {
      setBusy(false);
    }
  }

  const previewUrl = photo.kind === 'upload'
    ? photo.asset.uri
    : photo.kind === 'remove'
      ? null
      : user.photoUrl;

  return (
    <Section title="Edit profile">
      {savedNote && <Status>{savedNote}</Status>}
      {error && <Alert>{error}</Alert>}

      <Text style={styles.label}>Photo</Text>
      <View style={local.photoRow}>
        <Avatar name={displayName.trim() || user.displayName} photoUrl={previewUrl} size={64} />
        <View style={local.photoActions}>
          <View style={styles.row}>
            <Button label="Choose from gallery" variant="outline" disabled={busy}
              onPress={() => void pickPhoto('gallery')} style={local.smallBtn} />
            <Button label="Take a photo" variant="outline" disabled={busy}
              onPress={() => void pickPhoto('camera')} style={local.smallBtn} />
          </View>
          <View style={styles.row}>
            {photo.kind === 'keep' && user.photoUrl && (
              <Button label="Remove photo" variant="ghost" disabled={busy}
                onPress={() => { setPhoto({ kind: 'remove' }); setPhotoError(null); }} style={local.smallBtn} />
            )}
            {photo.kind === 'upload' && (
              <Button label="Don't use this photo" variant="ghost" disabled={busy}
                onPress={() => { setPhoto({ kind: 'keep' }); setPhotoError(null); }} style={local.smallBtn} />
            )}
            {photo.kind === 'remove' && (
              <Button label="Keep photo" variant="ghost" disabled={busy}
                onPress={() => { setPhoto({ kind: 'keep' }); setPhotoError(null); }} style={local.smallBtn} />
            )}
          </View>
        </View>
      </View>
      <Text style={local.hint}>
        {'JPG or PNG, up to 5 MB.'
          + (photo.kind === 'upload' ? ' The new photo is uploaded when you save.' : '')
          + (photo.kind === 'remove' ? ' Your photo will be removed when you save.' : '')}
      </Text>
      {photoError && <Text style={styles.fieldError}>{photoError}</Text>}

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

const local = StyleSheet.create({
  photoRow: { flexDirection: 'row', alignItems: 'center', gap: theme.spacing.medium },
  photoActions: { flex: 1, gap: 6 },
  smallBtn: { minHeight: 36, paddingHorizontal: 12 },
  hint: { color: theme.colors.muted, fontSize: theme.typography.label },
});
