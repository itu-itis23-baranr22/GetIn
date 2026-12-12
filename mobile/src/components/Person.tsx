import { Link } from 'expo-router';
import { StyleSheet, Text, View } from 'react-native';
import type { Trust, UserSummary } from '../api/types';
import { theme } from '../theme';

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

/** Profil bağlantılı ad + güven rozeti. */
export function Person({ user }: { user: UserSummary }) {
  return (
    <View style={styles.person}>
      <Link href={{ pathname: '/users/[id]', params: { id: user.id } }} style={styles.name}>
        {user.displayName}
      </Link>
      <TrustBadge trust={user.trust} />
    </View>
  );
}

const { colors, typography } = theme;
const styles = StyleSheet.create({
  person: { gap: 2, flexShrink: 1 },
  name: { color: colors.foreground, fontSize: 16, fontWeight: '600', textDecorationLine: 'underline' },
  row: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 8 },
  trust: { color: colors.muted, fontSize: typography.label },
  warning: {
    color: colors.foreground, fontSize: 12, fontWeight: '700', overflow: 'hidden',
    paddingHorizontal: 10, paddingVertical: 2, borderRadius: 999,
    borderWidth: 1, borderColor: colors.accent, backgroundColor: '#3a1f19',
  },
});
