import { fireEvent } from '@testing-library/react-native';
import { renderRouter, screen } from 'expo-router/testing-library';
import { getItemAsync } from 'expo-secure-store';
import type { CurrentUser, ListingSummary, Recommendations } from '../src/api/types';
import { fakeApi } from './fakeApi';
import { authResponses } from './fixtures/auth';
import { problemResponse } from './fixtures/problems';
import { listing, mert } from './fixtures/ratings';

jest.setTimeout(30_000);
jest.mock('expo-secure-store', () => ({
  deleteItemAsync: jest.fn(),
  getItemAsync: jest.fn(),
  setItemAsync: jest.fn(),
}));

const api = '/api/v1';
const hiking = { id: 'c-hiking', name: 'Hiking', description: '' };
const session = authResponses.login.success.body;
const userWithInterests: CurrentUser = {
  ...session.user,
  interests: [{ categoryId: hiking.id, categoryName: 'Hiking', experienceLevel: 'beginner' }],
};
const userWithoutInterests: CurrentUser = { ...session.user, interests: [] };

function summary(id: string, title: string): ListingSummary {
  const { description: _d, exactLocation: _e, requirements: _r, restrictedUniversity: _u, viewer: _v,
    createdAt: _c, updatedAt: _up, cancelledAt: _x, ...rest } = listing('none', mert, { status: 'open' });
  return { ...rest, id, title };
}

const recommendedListing = summary('l-rec', 'Belgrad Forest Sunrise');
const otherListing = summary('l-other', 'Evening Chess');

const common = {
  [`GET ${api}/categories`]: { status: 200, body: { items: [hiking] } },
  [`GET ${api}/listings?page=1&pageSize=20`]: {
    status: 200,
    body: { page: 1, pageSize: 20, totalItems: 1, items: [otherListing] },
  },
};

beforeEach(() => {
  jest.clearAllMocks();
  jest.mocked(getItemAsync).mockResolvedValue(session.accessToken);
});

it('does not fetch or render recommendations for anonymous visitors', async () => {
  jest.mocked(getItemAsync).mockResolvedValue(null);
  const backend = fakeApi(common);
  await renderRouter('./src/app', { initialUrl: '/' });
  expect(await screen.findByRole('link', { name: 'Evening Chess' })).toBeVisible();
  expect(screen.queryByText('Recommended for you')).toBeNull();
  expect(backend.callsTo('GET', `${api}/recommendations`)).toHaveLength(0);
});

it('shows recommended activities with history basis for a signed-in user (US-26-S1)', async () => {
  const body: Recommendations = { basis: 'interests_and_history', items: [recommendedListing] };
  fakeApi({
    ...common,
    [`GET ${api}/users/me`]: { status: 200, body: userWithInterests },
    [`GET ${api}/recommendations`]: { status: 200, body },
  });
  await renderRouter('./src/app', { initialUrl: '/' });
  expect(await screen.findByText('Based on your interests and past activities')).toBeVisible();
  expect(screen.getByRole('link', { name: 'Belgrad Forest Sunrise' })).toBeVisible();
});

it('shows interest-based recommendations for a newcomer without history (US-26-S2)', async () => {
  const body: Recommendations = { basis: 'interests', items: [recommendedListing] };
  fakeApi({
    ...common,
    [`GET ${api}/users/me`]: { status: 200, body: userWithInterests },
    [`GET ${api}/recommendations`]: { status: 200, body },
  });
  await renderRouter('./src/app', { initialUrl: '/' });
  expect(await screen.findByText('Based on your interests')).toBeVisible();
  expect(screen.getByRole('link', { name: 'Belgrad Forest Sunrise' })).toBeVisible();
});

it('prompts a user without interests to add them on Profile (UC-16 E1)', async () => {
  fakeApi({
    ...common,
    [`GET ${api}/users/me`]: { status: 200, body: userWithoutInterests },
    [`GET ${api}/recommendations`]: { status: 200, body: { basis: 'interests', items: [] } },
    [`GET ${api}/users/me/blocks?page=1&pageSize=50`]: {
      status: 200,
      body: { page: 1, pageSize: 50, totalItems: 0, items: [] },
    },
  });
  await renderRouter('./src/app', { initialUrl: '/' });
  expect(await screen.findByText(/Add interests on your profile/)).toBeVisible();
  await fireEvent.press(screen.getByRole('button', { name: 'Add interests' }));
  expect(screen).toHavePathname('/profile');
});

it('shows empty state when the user has interests but no matching recommendations (UC-16 E2)', async () => {
  fakeApi({
    ...common,
    [`GET ${api}/users/me`]: { status: 200, body: userWithInterests },
    [`GET ${api}/recommendations`]: { status: 200, body: { basis: 'interests', items: [] } },
  });
  await renderRouter('./src/app', { initialUrl: '/' });
  expect(await screen.findByText('No recommended activities right now.')).toBeVisible();
  expect(screen.queryByRole('button', { name: 'Add interests' })).toBeNull();
});

it('hides recommendations while filters are active and keeps discover working on service errors (NFR-11)', async () => {
  fakeApi({
    ...common,
    [`GET ${api}/users/me`]: { status: 200, body: userWithInterests },
    [`GET ${api}/recommendations`]: problemResponse(
      `${api}/recommendations`,
      503,
      'SERVICE_UNAVAILABLE',
      'Service unavailable',
      'Recommendations unavailable.',
    ),
    [`GET ${api}/listings?freeOnly=true&page=1&pageSize=20`]: {
      status: 200,
      body: { page: 1, pageSize: 20, totalItems: 1, items: [otherListing] },
    },
  });
  await renderRouter('./src/app', { initialUrl: '/' });
  expect(await screen.findByText('Recommendations could not be loaded right now.')).toBeVisible();
  expect(await screen.findByRole('link', { name: 'Evening Chess' })).toBeVisible();

  await fireEvent.press(screen.getByRole('button', { name: 'Filters' }));
  await fireEvent.press(screen.getByRole('button', { name: 'Free only' }));
  expect(screen.queryByText('Recommended for you')).toBeNull();
});
