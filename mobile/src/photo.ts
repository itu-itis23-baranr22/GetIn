import { ImageManipulator, SaveFormat } from 'expo-image-manipulator';
import { launchCameraAsync, launchImageLibraryAsync, requestCameraPermissionsAsync } from 'expo-image-picker';
import { Alert, Linking } from 'react-native';

/** Yüklenen fotoğrafın kenarı (piksel); sunucu da en fazla bu boyutta saklar. */
const PHOTO_SIZE = 512;

export type PhotoSource = 'camera' | 'gallery';

/** Fotoğrafın nereden geleceğini sorar; vazgeçilirse null. */
export function choosePhotoSource(): Promise<PhotoSource | null> {
  return new Promise((resolve) => {
    Alert.alert('Profile photo', 'Choose where your photo comes from.', [
      { text: 'Take a photo', onPress: () => resolve('camera') },
      { text: 'Choose from gallery', onPress: () => resolve('gallery') },
      { text: 'Cancel', style: 'cancel', onPress: () => resolve(null) },
    ], { cancelable: true, onDismiss: () => resolve(null) });
  });
}

/** Kamera izni; telefon izin penceresini artık açmıyorsa ayarlara yönlendirir. */
async function cameraAllowed(): Promise<boolean> {
  const { granted, canAskAgain } = await requestCameraPermissionsAsync();
  if (!granted && !canAskAgain) {
    Alert.alert('Camera is off for GetIn', 'Allow the camera for GetIn in the phone settings, or choose a photo from your gallery.', [
      { text: 'Not now', style: 'cancel' },
      { text: 'Open settings', onPress: () => void Linking.openSettings() },
    ]);
  }
  return granted;
}

/**
 * Fotoğraf çektirir ya da galeriden seçtirir, kare kırptırır ve küçültülmüş JPEG dosyasının yolunu
 * döner. Vazgeçilirse null. Yeniden kaydedilen görselde konum gibi EXIF bilgileri kalmaz.
 */
export async function pickPhoto(source: PhotoSource): Promise<string | null> {
  if (source === 'camera' && !(await cameraAllowed())) return null;
  const launch = source === 'camera' ? launchCameraAsync : launchImageLibraryAsync;
  const picked = await launch({ mediaTypes: ['images'], allowsEditing: true, aspect: [1, 1] });
  const asset = picked.assets?.[0];
  if (picked.canceled || !asset) return null;

  const context = ImageManipulator.manipulate(asset.uri);
  // Android'de kırpma ekranı atlanabilir; kare olmayan görsel ortadan kırpılır.
  const side = Math.min(asset.width, asset.height);
  if (asset.width !== asset.height) {
    context.crop({ originX: (asset.width - side) / 2, originY: (asset.height - side) / 2, width: side, height: side });
  }
  if (side > PHOTO_SIZE) context.resize({ width: PHOTO_SIZE, height: PHOTO_SIZE });
  const image = await context.renderAsync();
  return (await image.saveAsync({ format: SaveFormat.JPEG, compress: 0.8 })).uri;
}
