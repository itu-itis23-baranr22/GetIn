import { useState } from 'react';
import { View } from 'react-native';
import { errorMessage, fieldErrors } from '../api/client';
import { deletePhoto, updateMe, uploadPhoto } from '../api/endpoints';
import { ApiResponseError } from '../api/response';
import type { CurrentUser } from '../api/types';
import { useAuth } from '../auth/AuthProvider';
import { choosePhotoSource, pickPhoto } from '../photo';
import { Avatar } from './Avatar';
import { Alert, Button, styles as ui } from './ui';

/** Sunucuda fotoğraf uç noktası henüz yok (#167 yayımlanmadı). */
function notSupported(error: unknown): boolean {
  return error instanceof ApiResponseError && (error.status === 404 || error.status === 405);
}

/** Profil fotoğrafım: galeriden ya da kameradan ekleme, değiştirme ve kaldırma (US-04, FR-04). Hemen kaydedilir. */
export function ProfilePhoto({ user }: { user: CurrentUser }) {
  const { updateUser } = useAuth();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function choose() {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      let image: string | null;
      try {
        const source = await choosePhotoSource();
        image = source && await pickPhoto(source);
      } catch {
        setError('This photo could not be opened. Choose another one.');
        return;
      }
      if (image === null) return;
      const { id, photoUrl } = await uploadPhoto(image);
      updateUser((current) => (current.id === id ? { ...current, photoUrl } : current));
    } catch (caught) {
      setError(notSupported(caught)
        ? 'Photo upload is not available on the server yet.'
        : fieldErrors(caught).file ?? errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      try {
        await deletePhoto();
      } catch (caught) {
        if (!notSupported(caught)) throw caught;
        await updateMe({ photoUrl: null });
      }
      updateUser((current) => (current.id === user.id ? { ...current, photoUrl: null } : current));
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <View style={ui.row}>
        <Avatar name={user.displayName} photoUrl={user.photoUrl} size={80} />
        <Button variant="outline" label={busy ? 'Saving photo…' : user.photoUrl ? 'Change photo' : 'Add photo'}
          disabled={busy} onPress={() => void choose()} />
        {user.photoUrl && <Button variant="ghost" label="Remove photo" disabled={busy} onPress={() => void remove()} />}
      </View>
      {error && <Alert>{error}</Alert>}
    </>
  );
}
