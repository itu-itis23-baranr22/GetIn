import * as Location from 'expo-location';
import { useEffect, useRef, useState } from 'react';
import { StyleSheet, Text, TextInput, View } from 'react-native';
import { errorMessage, fieldErrors } from '../../api/client';
import { getCategories, searchListings } from '../../api/endpoints';
import type { Category, ListingSummary } from '../../api/types';
import { DiscoverMap } from '../../components/DiscoverMap';
import { ListingCard } from '../../components/ListingCard';
import { RecommendationsSection } from '../../components/RecommendationsSection';
import { Alert, Body, Button, Heading, Loading, Screen, Section, styles as ui } from '../../components/ui';
import {
  DIFFICULTIES,
  DISTANCES_KM,
  EMPTY_FILTERS,
  hasFilters,
  RANGES,
  searchQuery,
  type DiscoverFilters,
  type Point,
  type View as DiscoverView,
} from '../../discover';
import { theme } from '../../theme';

const STABLE_NOW = new Date(0);

type Results =
  | { key: string; kind: 'ok'; items: ListingSummary[]; totalItems: number; page: number }
  | { key: string; kind: 'error'; message: string; fields: Record<string, string> };

type LocationState = 'idle' | 'locating' | 'denied';

function Chip({ label, selected, onPress }: { label: string; selected: boolean; onPress: () => void }) {
  return <Button label={label} variant={selected ? 'primary' : 'outline'} selected={selected} onPress={onPress} style={styles.chip} />;
}

/**
 * Keşif (US-16, US-17, US-35): arama, filtreler, liste ve harita. Konum izni verilirse mesafeler
 * gelir ve yarıçapla süzülebilir; verilmezse haritaya uzun basarak nokta seçilir.
 */
export default function Discover() {
  const [filters, setFilters] = useState<DiscoverFilters>(EMPTY_FILTERS);
  const [draftQuery, setDraftQuery] = useState('');
  const [view, setView] = useState<DiscoverView>('list');
  const [page, setPage] = useState(1);
  const [point, setPoint] = useState<Point | null>(null);
  const [location, setLocation] = useState<LocationState>('idle');
  const [showFilters, setShowFilters] = useState(false);
  const [categories, setCategories] = useState<Category[]>([]);
  const [results, setResults] = useState<Results | null>(null);
  const locationRequest = useRef(0);

  // Anahtar sabit bir zamanla kurulur; tarih aralığı seçiliyken her render'da değişip döngüye girmesin.
  const key = searchQuery(filters, { point, view, page: 1, now: STABLE_NOW });

  useEffect(() => {
    let active = true;
    getCategories()
      .then((list) => active && setCategories(list.items))
      .catch(() => undefined); // kategoriler yüklenemezse yalnızca o filtre boş kalır
    return () => {
      active = false;
    };
  }, []);

  // Filtre, nokta ya da görünüm değişince ilk sayfa; "Load more" sonraki sayfaları ekler.
  useEffect(() => {
    let active = true;
    searchListings(searchQuery(filters, { point, view, page }))
      .then((result) => {
        if (!active) return;
        setResults((previous) => ({
          key,
          kind: 'ok',
          items: page > 1 && previous?.key === key && previous.kind === 'ok' ? [...previous.items, ...result.items] : result.items,
          totalItems: result.totalItems,
          page,
        }));
      })
      .catch((error: unknown) => {
        if (active) setResults({ key, kind: 'error', message: errorMessage(error), fields: fieldErrors(error) });
      });
    return () => {
      active = false;
    };
    // `key` filtreleri, noktayı ve görünümü kapsar.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, page]);

  function update(patch: Partial<DiscoverFilters>) {
    setPage(1);
    setFilters((previous) => ({ ...previous, ...patch }));
  }

  async function locate() {
    const request = ++locationRequest.current;
    setLocation('locating');
    try {
      const permission = await Location.requestForegroundPermissionsAsync();
      if (permission.status !== 'granted') throw new Error('denied');
      const position = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced });
      if (request !== locationRequest.current) return;
      setLocation('idle');
      setPage(1);
      setPoint({ lat: position.coords.latitude, lng: position.coords.longitude });
    } catch {
      if (request === locationRequest.current) setLocation('denied');
    }
  }

  function pickPoint(next: Point) {
    locationRequest.current += 1;
    setLocation('idle');
    setPage(1);
    setPoint(next);
  }

  function showMap() {
    setView('map');
    setPage(1);
    // US-17-S1: haritayı açınca konum istenir; izin yoksa nokta seçtirilir (US-17-S2).
    if (!point && location !== 'locating') void locate();
  }

  const current = results?.key === key ? results : null;
  const fields = current?.kind === 'error' ? current.fields : {};

  return (
    <Screen>
      <Heading>Discover</Heading>
      <Body muted>Find activities to join near you.</Body>

      <View style={styles.search}>
        <TextInput
          accessibilityLabel="Search activities"
          placeholder="Search, e.g. laser tag"
          placeholderTextColor={theme.colors.muted}
          returnKeyType="search"
          value={draftQuery}
          onChangeText={setDraftQuery}
          onSubmitEditing={() => update({ q: draftQuery })}
          style={[ui.input, styles.searchInput]}
        />
        <Button label="Search" onPress={() => update({ q: draftQuery })} />
      </View>
      {fields.q && <Text style={ui.fieldError}>{fields.q}</Text>}

      <View style={ui.row}>
        <Chip label="List" selected={view === 'list'} onPress={() => { setView('list'); setPage(1); }} />
        <Chip label="Map" selected={view === 'map'} onPress={showMap} />
        <Button variant="outline" label={showFilters ? 'Hide filters' : 'Filters'} onPress={() => setShowFilters(!showFilters)} />
        {point ? (
          <Button variant="ghost" label="Clear location" onPress={() => { setPage(1); setPoint(null); update({ radiusKm: null }); }} />
        ) : (
          <Button variant="ghost" label={location === 'locating' ? 'Locating…' : 'Use my location'}
            disabled={location === 'locating'} onPress={() => void locate()} />
        )}
      </View>
      {location === 'denied' && (
        <Body muted>Location is off. Allow it in the settings, or long-press the map to choose a place.</Body>
      )}

      {showFilters && (
        <Section title="Filters">
          {categories.length > 0 && (
            <>
              <Text style={ui.label}>Category</Text>
              <View style={ui.row}>
                {categories.map((category) => {
                  const selected = filters.categories.includes(category.id);
                  return (
                    <Chip key={category.id} label={category.name} selected={selected} onPress={() => update({
                      categories: selected
                        ? filters.categories.filter((id) => id !== category.id)
                        : [...filters.categories, category.id],
                    })} />
                  );
                })}
              </View>
            </>
          )}
          <Text style={ui.label}>Date</Text>
          <View style={ui.row}>
            {RANGES.map((range) => (
              <Chip key={range.value} label={range.label} selected={filters.range === range.value}
                onPress={() => update({ range: range.value })} />
            ))}
          </View>
          <Text style={ui.label}>Difficulty</Text>
          <View style={ui.row}>
            {DIFFICULTIES.map((item) => (
              <Chip key={item.value} label={item.label} selected={filters.difficulty === item.value}
                onPress={() => update({ difficulty: filters.difficulty === item.value ? null : item.value })} />
            ))}
          </View>
          <Text style={ui.label}>Cost</Text>
          <View style={ui.row}>
            <Chip label="Free only" selected={filters.freeOnly} onPress={() => update({ freeOnly: !filters.freeOnly, maxCost: '' })} />
            {!filters.freeOnly && (
              <TextInput
                accessibilityLabel="Maximum cost per person (TRY)"
                placeholder="Max ₺"
                placeholderTextColor={theme.colors.muted}
                keyboardType="numeric"
                value={filters.maxCost}
                onChangeText={(maxCost) => update({ maxCost: maxCost.replace(/[^0-9.]/g, '') })}
                style={[ui.input, styles.cost]}
              />
            )}
          </View>
          {fields.maxCost && <Text style={ui.fieldError}>{fields.maxCost}</Text>}
          <Text style={ui.label}>Distance</Text>
          {point ? (
            <View style={ui.row}>
              <Chip label="Any" selected={filters.radiusKm === null} onPress={() => update({ radiusKm: null })} />
              {DISTANCES_KM.map((km) => (
                <Chip key={km} label={`${km} km`} selected={filters.radiusKm === km} onPress={() => update({ radiusKm: km })} />
              ))}
            </View>
          ) : (
            <Body muted>Use your location to filter by distance.</Body>
          )}
          {hasFilters(filters) && (
            <Button variant="ghost" label="Clear filters" onPress={() => {
              setDraftQuery('');
              update({ ...EMPTY_FILTERS });
            }} />
          )}
        </Section>
      )}

      {view === 'list' && !hasFilters(filters) && <RecommendationsSection />}

      {!current ? (
        <Loading label="Loading activities…" />
      ) : current.kind === 'error' ? (
        <Alert>{current.message}</Alert>
      ) : view === 'map' ? (
        <DiscoverMap listings={current.items} point={point} onPickPoint={pickPoint} />
      ) : current.items.length === 0 ? (
        <Body muted>{hasFilters(filters) ? 'No activities match these filters.' : 'No upcoming activities yet.'}</Body>
      ) : (
        <>
          <Body muted>{`${current.totalItems} ${current.totalItems === 1 ? 'activity' : 'activities'}`}</Body>
          {current.items.map((listing) => <ListingCard key={listing.id} listing={listing} />)}
          {current.items.length < current.totalItems && (
            <Button variant="outline" label="Load more" onPress={() => setPage(current.page + 1)} />
          )}
        </>
      )}
    </Screen>
  );
}

const styles = StyleSheet.create({
  search: { flexDirection: 'row', gap: theme.spacing.small, alignItems: 'center' },
  searchInput: { flex: 1 },
  chip: { minHeight: 36, paddingHorizontal: 12 },
  cost: { minWidth: 110 },
});
