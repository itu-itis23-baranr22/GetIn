import { renderRouter, screen, within } from 'expo-router/testing-library';
import { getItemAsync } from 'expo-secure-store';
import type { ListingSummary, UserSummary } from '../src/api/types';
import { fakeApi } from './fakeApi';
import { ece, listing, listingId, mert, session } from './fixtures/ratings';

// #39 (US-07; FR-07, FR-08): doğrulanmış öğrenci organizatörün üniversite rozeti.
jest.setTimeout(30_000);
jest.mock('expo-secure-store', () => ({
  deleteItemAsync: jest.fn(),
  getItemAsync: jest.fn(),
  setItemAsync: jest.fn(),
}));

const api = '/api/v1';
const itu = { universityId: '60000000-0000-4000-8000-000000000001', universityName: 'İstanbul Teknik Üniversitesi' };
const verifiedEce: UserSummary = { ...ece, verifiedStudent: itu };

function summary(id: string, title: string, organizer: UserSummary): ListingSummary {
  const { description: _d, exactLocation: _e, requirements: _r, restrictedUniversity: _u, viewer: _v,
    createdAt: _c, updatedAt: _up, cancelledAt: _x, ...rest } = listing('none', organizer, { status: 'open' });
  return { ...rest, id, title };
}

describe('listing cards', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    jest.mocked(getItemAsync).mockResolvedValue(null);
  });

  it('shows the university badge only for verified-student organizers', async () => {
    const items = [summary('l1', 'Morning hike', verifiedEce), summary('l2', 'Laser tag night', mert)];
    fakeApi({
      [`GET ${api}/categories`]: { status: 200, body: { items: [] } },
      [`GET ${api}/listings?page=1&pageSize=20`]: { status: 200, body: { page: 1, pageSize: 20, totalItems: 2, items } },
    });
    await renderRouter('./src/app', { initialUrl: '/' });

    const verifiedCard = await screen.findByRole('link', { name: 'Morning hike' });
    expect(within(verifiedCard).getByText('✓ Verified student · İstanbul Teknik Üniversitesi')).toBeVisible();
    const otherCard = screen.getByRole('link', { name: 'Laser tag night' });
    expect(within(otherCard).queryByText(/Verified student/)).toBeNull();
    expect(screen.getAllByText(/Verified student/)).toHaveLength(1);
  });
});

describe('listing detail', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    jest.mocked(getItemAsync).mockResolvedValue(session.accessToken);
  });

  const routes = (organizer: UserSummary) => ({
    [`GET ${api}/users/me`]: { status: 200, body: session.user },
    [`GET ${api}/listings/${listingId}`]: {
      status: 200,
      body: listing('none', organizer, { status: 'open', startTime: '2099-01-04T09:00:00+03:00' }),
    },
  });

  it('shows the organizer’s university badge', async () => {
    fakeApi(routes(verifiedEce));
    await renderRouter('./src/app', { initialUrl: `/activity/${listingId}` });

    expect(await screen.findByLabelText('Verified student of İstanbul Teknik Üniversitesi')).toBeVisible();
    expect(screen.getByText('Ece Kaya')).toBeVisible();
  });

  it('shows no badge for an organizer who is not a verified student', async () => {
    fakeApi(routes(ece));
    await renderRouter('./src/app', { initialUrl: `/activity/${listingId}` });

    expect(await screen.findByText('Ece Kaya')).toBeVisible();
    expect(screen.queryByText(/Verified student/)).toBeNull();
  });
});
