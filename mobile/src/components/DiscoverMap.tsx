import { useRouter } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import MapView, { Marker } from 'react-native-maps';
import type { ListingSummary } from '../api/types';
import type { Point } from '../discover';
import { formatDateTime } from '../format';
import { theme } from '../theme';
import { Body, Button, Section } from './ui';

const ISTANBUL: Point = { lat: 41.0082, lng: 28.9784 };

/**
 * Haritada ilanlar (US-17): her ilan ilçe merkezinde gösterilir; tam buluşma noktası yoktur (FR-13).
 * Haritaya dokunarak konum seçilebilir (konum izni yoksa, US-17-S2).
 */
export function DiscoverMap({ listings, point, onPickPoint }: {
  listings: ListingSummary[];
  point: Point | null;
  onPickPoint: (point: Point) => void;
}) {
  const router = useRouter();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const center = point ?? (listings[0] ? listings[0].publicArea.center : ISTANBUL);
  const selected = listings.find((item) => item.id === selectedId) ?? null;

  return (
    <View style={styles.wrapper}>
      <MapView
        accessibilityLabel="Map of activities"
        style={styles.map}
        initialRegion={{ latitude: center.lat, longitude: center.lng, latitudeDelta: 0.3, longitudeDelta: 0.3 }}
        showsUserLocation={point !== null}
        onLongPress={(event) => {
          const { latitude, longitude } = event.nativeEvent.coordinate;
          onPickPoint({ lat: latitude, lng: longitude });
        }}
      >
        {listings.map((listing) => (
          <Marker
            key={listing.id}
            identifier={listing.id}
            coordinate={{ latitude: listing.publicArea.center.lat, longitude: listing.publicArea.center.lng }}
            title={listing.title}
            description={`${listing.publicArea.district} · ${formatDateTime(listing.startTime)}`}
            pinColor={theme.colors.accent}
            onPress={() => setSelectedId(listing.id)}
          />
        ))}
      </MapView>
      <Body muted>Pins show the district centre, not the exact meeting point. Long-press the map to search around a place.</Body>
      {selected && (
        <Section title={selected.category.name}>
          <Body>{selected.title}</Body>
          <Body muted>{`${formatDateTime(selected.startTime)} · ${selected.publicArea.district}`}</Body>
          <Button label="Open activity" accessibilityLabel={`Open ${selected.title}`}
            onPress={() => router.push({ pathname: '/activity/[id]', params: { id: selected.id } })} />
        </Section>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  wrapper: { gap: theme.spacing.small },
  map: { height: 380, borderRadius: 16, overflow: 'hidden' },
});
