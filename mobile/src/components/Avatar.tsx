import { useState } from 'react';
import { Image, StyleSheet, Text, View } from 'react-native';
import { API_URL } from '../config';
import { theme } from '../theme';

function initials(name: string): string {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((part) => [...part][0]!.toUpperCase()).join('');
}

/** Yüklenen fotoğraf API köküne göre bir yoldur, web'den girilen bağlantı ise tam adrestir. */
function sourceOf(photoUrl: string): string {
  return photoUrl.startsWith('/') ? `${API_URL}${photoUrl}` : photoUrl;
}

/** Profil fotoğrafı; yoksa ya da yüklenemezse adın baş harfleri. */
export function Avatar({ name, photoUrl, size = 40 }: { name: string; photoUrl: string | null; size?: number }) {
  const [failedUrl, setFailedUrl] = useState<string | null>(null);
  const shape = { width: size, height: size, borderRadius: size / 2 };

  if (photoUrl && failedUrl !== photoUrl) {
    return (
      <Image source={{ uri: sourceOf(photoUrl) }} accessibilityLabel={`Photo of ${name}`} accessibilityRole="image"
        onError={() => setFailedUrl(photoUrl)} style={[styles.photo, shape]} />
    );
  }
  return (
    <View accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={[styles.fallback, shape]}>
      <Text style={[styles.initials, { fontSize: size * 0.36 }]}>{initials(name)}</Text>
    </View>
  );
}

const { colors } = theme;
const styles = StyleSheet.create({
  photo: { borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  fallback: { alignItems: 'center', justifyContent: 'center', backgroundColor: colors.border },
  initials: { color: colors.foreground, fontWeight: '700' },
});
