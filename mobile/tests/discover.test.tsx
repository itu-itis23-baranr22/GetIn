import { fireEvent } from '@testing-library/react-native';
import { renderRouter, screen } from 'expo-router/testing-library';
import { getForegroundPermissionsAsync, requestForegroundPermissionsAsync } from 'expo-location';
import { Alert } from 'react-native';
import { getItemAsync } from 'expo-secure-store';
import type { ListingSummary } from '../src/api/types';
import { fakeApi } from './fakeApi';
import { validationProblem } from './fixtures/problems';
import { listing, mert } from './fixtures/ratings';

jest.setTimeout(30_000);
jest.mock('expo-secure-store', () => ({
  deleteItemAsync: jest.fn(),
  getItemAsync: jest.fn(),
  setItemAsync: jest.fn(),
}));
beforeEach(() => {
  jest.clearAllMocks();
  jest.mocked(getItemAsync).mockResolvedValue(null);
});

const api = '/api/v1';
const hiking = { id: 'c-hiking', name: 'Hiking', description: '' };
const climbing = { id: 'c-climbing', name: 'Climbing', description: '' };

function summary(id: string, title: string, extra: Partial<ListingSummary> = {}): ListingSummary {
  const { description: _d, exactLocation: _e, requirements: _r, restrictedUniversity: _u, viewer: _v,
    createdAt: _c, updatedAt: _up, cancelledAt: _x, ...rest } = listing('none', mert, { status: 'open' });
  return { ...rest, id, title, ...extra };
}

const page = (items: ListingSummary[], totalItems = items.length) => ({
  status: 200, body: { page: 1, pageSize: 20, totalItems, items },
});
const base = {
  [`GET ${api}/categories`]: { status: 200, body: { items: [hiking, climbing] } },
};

it('lists upcoming activities, searches and filters by category and cost (US-16, US-35)', async () => {
  const backend = fakeApi({
    ...base,
    [`GET ${api}/listings?page=1&pageSize=20`]: page([summary('l1', 'Morning hike'), summary('l2', 'Laser tag night')]),
    [`GET ${api}/listings?q=laser&page=1&pageSize=20`]: page([summary('l2', 'Laser tag night')]),
    [`GET ${api}/listings?q=laser&category=c-climbing&page=1&pageSize=20`]: page([]),
    [`GET ${api}/listings?q=laser&category=c-climbing&freeOnly=true&page=1&pageSize=20`]: page([]),
  });
  await renderRouter('./src/app', { initialUrl: '/' });
  expect(await screen.findByRole('link', { name: 'Morning hike' })).toBeVisible();
  expect(screen.getByText('2 activities')).toBeVisible();

  await fireEvent.changeText(screen.getByLabelText('Search activities'), ' laser ');
  await fireEvent.press(screen.getByRole('button', { name: 'Search' }));
  expect(await screen.findByText('1 activity')).toBeVisible();
  expect(screen.queryByRole('link', { name: 'Morning hike' })).toBeNull();

  await fireEvent.press(screen.getByRole('button', { name: 'Filters' }));
  await fireEvent.press(await screen.findByRole('button', { name: 'Climbing' }));
  expect(await screen.findByText('No activities match these filters.')).toBeVisible();
  await fireEvent.press(screen.getByRole('button', { name: 'Free only' }));
  expect(backend.callsTo('GET', `${api}/listings?q=laser&category=c-climbing&freeOnly=true&page=1&pageSize=20`)).toHaveLength(1);
});

it('uses the device location for distances and filters by radius (US-16)', async () => {
  const near = '&lat=41.01510&lng=28.97950';
  const backend = fakeApi({
    ...base,
    [`GET ${api}/listings?page=1&pageSize=20`]: page([summary('l1', 'Morning hike')]),
    [`GET ${api}/listings?${near.slice(1)}&page=1&pageSize=20`]: page([summary('l1', 'Morning hike', { distanceKm: 4 })]),
    [`GET ${api}/listings?${near.slice(1)}&radiusKm=5&page=1&pageSize=20`]: page([summary('l1', 'Morning hike', { distanceKm: 4 })]),
  });
  await renderRouter('./src/app', { initialUrl: '/' });
  await screen.findByRole('link', { name: 'Morning hike' });
  await fireEvent.press(screen.getByRole('button', { name: 'Use my location' }));
  expect(await screen.findByText(/Sarıyer · 4 km/)).toBeVisible();

  await fireEvent.press(screen.getByRole('button', { name: 'Filters' }));
  await fireEvent.press(screen.getByRole('button', { name: '5 km' }));
  expect(await screen.findByRole('button', { name: '5 km', selected: true })).toBeVisible();
  expect(backend.callsTo('GET', `${api}/listings?${near.slice(1)}&radiusKm=5&page=1&pageSize=20`)).toHaveLength(1);
});

it('shows pins on the map and lets the user pick a place when location is denied (US-17)', async () => {
  jest.mocked(getForegroundPermissionsAsync).mockResolvedValueOnce({ status: 'undetermined', canAskAgain: true } as never);
  jest.mocked(requestForegroundPermissionsAsync).mockResolvedValueOnce({ status: 'denied' } as never);
  const popup = jest.spyOn(Alert, 'alert').mockImplementation((_title, _text, buttons) => {
    buttons?.find((button) => button.text === 'Continue')?.onPress?.();
  });
  const backend = fakeApi({
    ...base,
    [`GET ${api}/listings?page=1&pageSize=20`]: page([summary('l1', 'Morning hike')]),
    [`GET ${api}/listings?page=1&pageSize=100`]: page([summary('l1', 'Morning hike'), summary('l2', 'Laser tag night')]),
    [`GET ${api}/listings?lat=41.10000&lng=29.10000&page=1&pageSize=100`]: page([summary('l2', 'Laser tag night', { distanceKm: 2 })]),
    [`GET ${api}/listings/l2`]: { status: 200, body: listing('none') },
  });
  await renderRouter('./src/app', { initialUrl: '/' });
  await screen.findByRole('link', { name: 'Morning hike' });
  await fireEvent.press(screen.getByRole('button', { name: 'Map' }));

  expect(await screen.findByText(/Location is off/)).toBeVisible();
  expect(popup.mock.calls.map(([title]) => title)).toEqual(['Use your location?']);
  popup.mockRestore();
  expect(await screen.findByRole('button', { name: 'Pin: Laser tag night' })).toBeVisible();

  await fireEvent(screen.getByLabelText('Map of activities'), 'longPress');
  expect(await screen.findByRole('button', { name: 'Clear location' })).toBeVisible();
  expect(backend.callsTo('GET', `${api}/listings?lat=41.10000&lng=29.10000&page=1&pageSize=100`)).toHaveLength(1);

  await fireEvent.press(await screen.findByRole('button', { name: 'Pin: Laser tag night' }));
  await fireEvent.press(screen.getByRole('button', { name: 'Open Laser tag night' }));
  expect(screen).toHavePathname('/activity/l2');
});

it('loads more results and shows validation errors from the backend', async () => {
  fakeApi({
    ...base,
    [`GET ${api}/listings?page=1&pageSize=20`]: page([summary('l1', 'Morning hike')], 2),
    [`GET ${api}/listings?page=2&pageSize=20`]: { status: 200, body: { page: 2, pageSize: 20, totalItems: 2, items: [summary('l2', 'Laser tag night')] } },
    [`GET ${api}/listings?maxCost=5.5.5&page=1&pageSize=20`]: validationProblem(`${api}/listings`, {
      field: 'query.maxCost', code: 'float_parsing', message: 'Enter a number.',
    }),
  });
  await renderRouter('./src/app', { initialUrl: '/' });
  await screen.findByRole('link', { name: 'Morning hike' });
  await fireEvent.press(screen.getByRole('button', { name: 'Load more' }));
  expect(await screen.findByRole('link', { name: 'Laser tag night' })).toBeVisible();
  expect(screen.getByRole('link', { name: 'Morning hike' })).toBeVisible();
  expect(screen.queryByRole('button', { name: 'Load more' })).toBeNull();

  await fireEvent.press(screen.getByRole('button', { name: 'Filters' }));
  await fireEvent.changeText(screen.getByLabelText('Maximum cost per person (TRY)'), '5.5.5');
  expect(await screen.findByText('Enter a number.')).toBeVisible();
});

it('fetches once for Next 7 days without looping across re-renders', async () => {
  const expectedEnd = new Date();
  expectedEnd.setDate(expectedEnd.getDate() + 7);
  expectedEnd.setHours(23, 59, 59, 0);
  const weekPath = `${api}/listings?to=${encodeURIComponent(expectedEnd.toISOString())}&page=1&pageSize=20`;
  const backend = fakeApi({
    ...base,
    [`GET ${api}/listings?page=1&pageSize=20`]: page([summary('l1', 'Morning hike')]),
    [`GET ${weekPath}`]: page([summary('l2', 'Next week hike')]),
  });
  await renderRouter('./src/app', { initialUrl: '/' });
  await screen.findByRole('link', { name: 'Morning hike' });

  await fireEvent.press(screen.getByRole('button', { name: 'Filters' }));
  await fireEvent.press(screen.getByRole('button', { name: 'Next 7 days' }));
  expect(await screen.findByRole('link', { name: 'Next week hike' })).toBeVisible();

  // Başka bir state değişimi yeniden render tetiklediğinde aynı tarih filtresi tekrar istek atmaz.
  await fireEvent.changeText(screen.getByLabelText('Search activities'), 'a');
  expect(screen.getByRole('link', { name: 'Next week hike' })).toBeVisible();
  expect(backend.callsTo('GET', weekPath)).toHaveLength(1);
});
