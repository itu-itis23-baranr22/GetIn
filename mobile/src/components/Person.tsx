import { Link } from 'expo-router';
import { StyleSheet, Text, View } from 'react-native';
import type { Trust, UserSummary, VerifiedStudentBadge } from '../api/types';
import { theme } from '../theme';
import { Avatar } from './Avatar';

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

/** Fotoğraf, profil bağlantılı ad, öğrenci rozeti ve güven rozeti. */
export function Person({ user }: { user: UserSummary }) {
  return (
    <View style={styles.person}>
      <Avatar name={user.displayName} photoUrl={user.photoUrl} />
      <View style={styles.details}>
        <Link href={{ pathname: '/users/[id]', params: { id: user.id } }} style={styles.name}>
          {user.displayName}
        </Link>
        <StudentBadge badge={user.verifiedStudent} />
        <TrustBadge trust={user.trust} />
      </View>
    </View>
  );
}

const { colors, typography } = theme;
const styles = StyleSheet.create({
  person: { flexDirection: 'row', alignItems: 'flex-start', gap: 10, flexShrink: 1 },
  details: { gap: 2, flexShrink: 1 },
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
