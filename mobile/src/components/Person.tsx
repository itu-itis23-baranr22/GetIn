import { Link } from 'expo-router';
import { Image, StyleSheet, Text, View } from 'react-native';
import type { Trust, UserSummary, VerifiedStudentBadge } from '../api/types';
import { theme } from '../theme';

function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => [...part][0]!.toUpperCase())
    .join('') || '?';
}

/** Profil fotoğrafı ya da baş harfler (#167). */
export function Avatar({ name, photoUrl, size = 64 }: { name: string; photoUrl: string | null; size?: number }) {
  const frame = { width: size, height: size, borderRadius: size / 2 };
  if (photoUrl) {
    return (
      <Image
        source={{ uri: photoUrl }}
        accessibilityLabel={`${name} profile photo`}
        style={[styles.avatarImage, frame]}
      />
    );
  }
  return (
    <View accessibilityLabel={`${name} initials`} style={[styles.avatarFallback, frame]}>
      <Text style={[styles.avatarInitials, { fontSize: Math.round(size * 0.36) }]}>{initials(name)}</Text>
    </View>
  );
}

/** Güven puanı etiketi; en az 3 puan sayılana kadar "New member" (FR-35, US-25). */
export function trustLabel(trust: Pick<Trust, 'score' | 'isNewMember'>): string {
  if (trust.isNewMember || trust.score === null) return 'New member';
  return `${Math.round(trust.score * 10) / 10} / 5`;
}

/** Güven puanı ve sık iptal edenler için uyarı rozeti (US-25, US-42). */
export function TrustBadge({ trust }: { trust: Trust }) {
  return (
    <View style={styles.row}>
      <Text style={styles.trust} accessibilityLabel={`Trust ${trustLabel(trust)}`}>★ {trustLabel(trust)}</Text>
      {trust.oftenCancels && (
        <Text style={styles.warning} accessibilityLabel="Warning: often cancels or does not show up">
          Often cancels
        </Text>
      )}
    </View>
  );
}

/** Doğrulanmış öğrenci rozeti ve üniversitesi (US-07; FR-07, FR-08). Doğrulanmamışsa hiçbir şey gösterilmez. */
export function StudentBadge({ badge }: { badge: VerifiedStudentBadge | null }) {
  if (!badge) return null;
  return (
    <Text style={styles.badge} accessibilityLabel={`Verified student of ${badge.universityName}`}>
      {`✓ Verified student · ${badge.universityName}`}
    </Text>
  );
}

/** Profil bağlantılı ad, öğrenci rozeti ve güven rozeti. */
export function Person({ user }: { user: UserSummary }) {
  return (
    <View style={styles.person}>
      <Link href={{ pathname: '/users/[id]', params: { id: user.id } }} style={styles.name}>
        {user.displayName}
      </Link>
      <StudentBadge badge={user.verifiedStudent} />
      <TrustBadge trust={user.trust} />
    </View>
  );
}

const { colors, typography } = theme;
const styles = StyleSheet.create({
  avatarImage: { backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border },
  avatarFallback: {
    alignItems: 'center', justifyContent: 'center',
    backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border,
  },
  avatarInitials: { color: colors.foreground, fontWeight: '700' },
  person: { gap: 2, flexShrink: 1 },
  name: { color: colors.foreground, fontSize: 16, fontWeight: '600', textDecorationLine: 'underline' },
  row: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 8 },
  trust: { color: colors.muted, fontSize: typography.label },
  badge: {
    alignSelf: 'flex-start', color: colors.foreground, fontSize: 12, fontWeight: '700', overflow: 'hidden',
    paddingHorizontal: 10, paddingVertical: 2, borderRadius: 999, borderWidth: 1, borderColor: colors.border,
  },
  warning: {
    color: colors.foreground, fontSize: 12, fontWeight: '700', overflow: 'hidden',
    paddingHorizontal: 10, paddingVertical: 2, borderRadius: 999,
    borderWidth: 1, borderColor: colors.accent, backgroundColor: '#3a1f19',
  },
});
