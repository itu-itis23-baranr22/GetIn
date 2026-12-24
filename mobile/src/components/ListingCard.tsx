import { Link } from 'expo-router';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import type { ListingSummary } from '../api/types';
import { formatCost, formatDateTime } from '../format';
import { minimumStatus } from '../minimum';
import { theme } from '../theme';
import { StudentBadge, trustLabel } from './Person';

/**
 * Keşif listesindeki ilan kartı; dokununca ilan detayı açılır. Tam buluşma noktası yoktur (FR-13).
 * Organizatör doğrulanmış öğrenciyse üniversite rozeti gösterilir (FR-08).
 */
export function ListingCard({ listing }: { listing: ListingSummary }) {
  const places = listing.waitlistOnly ? 'Full · waitlist' : `${listing.placesLeft} places left`;
  const minimum = minimumStatus(listing);
  const distance = listing.distanceKm !== null ? ` · ${listing.distanceKm} km` : '';
  return (
    <Link href={{ pathname: '/activity/[id]', params: { id: listing.id } }} asChild>
      <Pressable accessibilityRole="link" accessibilityLabel={listing.title} style={styles.card}>
        <Text style={styles.category}>{listing.category.name.toUpperCase()}</Text>
        <Text style={styles.title}>{listing.title}</Text>
        <Text style={styles.meta}>{`${formatDateTime(listing.startTime)} · ${listing.publicArea.district}${distance}`}</Text>
        <View style={styles.row}>
          <Text style={styles.meta}>{`${places} · ${formatCost(listing.cost)}`}</Text>
          {minimum && <Text style={styles.meta}>{`· ${minimum.text}`}</Text>}
          {listing.club && <Text style={styles.meta}>{`· ${listing.club.name}`}</Text>}
        </View>
        <Text style={styles.meta}>
          {`${listing.organizer.displayName} · ★ ${trustLabel(listing.organizer.trust)}${listing.organizer.trust.oftenCancels ? ' · Often cancels' : ''}`}
        </Text>
        <StudentBadge badge={listing.organizer.verifiedStudent} />
      </Pressable>
    </Link>
  );
}

const { colors, typography } = theme;
const styles = StyleSheet.create({
  card: {
    gap: 4, padding: 16, borderRadius: 16, borderWidth: 1,
    borderColor: colors.border, backgroundColor: colors.surface,
  },
  category: { color: colors.accent, fontSize: 11, fontWeight: '700', letterSpacing: 1.2 },
  title: { color: colors.foreground, fontSize: 18, fontWeight: '700' },
  meta: { color: colors.muted, fontSize: typography.label },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: 4 },
});
