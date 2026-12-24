import { fireEvent } from '@testing-library/react-native';
import { renderRouter, screen, within } from 'expo-router/testing-library';
import { getItemAsync } from 'expo-secure-store';
import type { ListingSummary } from '../src/api/types';
import {
  EMPTY_LISTING,
  minimumLabel,
  toCreateInput,
  toUpdateInput,
  validateListing,
  type ListingFormValues,
  type MinParticipantsRules,
} from '../src/listing-form';
import { fakeApi } from './fakeApi';
import { ece, listing, listingId, me, session } from './fixtures/ratings';

jest.setTimeout(30_000);
jest.mock('expo-secure-store', () => ({
  deleteItemAsync: jest.fn(),
  getItemAsync: jest.fn(),
  setItemAsync: jest.fn(),
}));
beforeEach(() => {
  jest.clearAllMocks();
  jest.mocked(getItemAsync).mockResolvedValue(session.accessToken);
});

const api = '/api/v1';
const listingPath = `${api}/listings/${listingId}`;
const hiking = { id: '40000000-0000-4000-8000-000000000001', name: 'Hiking', description: '' };
const base = {
  [`GET ${api}/users/me`]: { status: 200, body: session.user },
  [`GET ${api}/categories`]: { status: 200, body: { items: [hiking] } },
  [`GET ${api}/universities`]: { status: 200, body: { items: [] } },
};
const organizerRoutes = {
  [`GET ${listingPath}/join-requests?status=pending&status=waitlisted&status=offered&pageSize=100`]: {
    status: 200, body: { page: 1, pageSize: 100, totalItems: 0, items: [] },
  },
  [`GET ${listingPath}/participants`]: { status: 200, body: { organizer: me, items: [] } },
  [`GET ${listingPath}/messages?limit=100`]: {
    status: 200, body: { items: [], nextCursor: null, syncedAt: '2030-01-02T11:00:00+03:00' },
  },
};

function summary(id: string, title: string, extra: Partial<ListingSummary> = {}): ListingSummary {
  const { description: _d, exactLocation: _e, requirements: _r, restrictedUniversity: _u, viewer: _v,
    createdAt: _c, updatedAt: _up, cancelledAt: _x, cancelReason: _cr, ...rest } = listing('none', ece, { status: 'open' });
  return { ...rest, id, title, ...extra };
}

describe('minimum participants rules (#171)', () => {
  const now = new Date('2026-12-24T12:00:00+03:00');
  const filled: ListingFormValues = {
    ...EMPTY_LISTING,
    title: 'Five-a-side football',
    categoryId: hiking.id,
    description: 'Friendly evening match.',
    date: '2026-12-25',
    time: '18:00',
    capacity: '11',
    minParticipants: '6',
    point: { lat: 41.1, lng: 29.1 },
    address: 'Pitch 2',
  };

  it('formats minimum indicators', () => {
    expect(minimumLabel({ minParticipants: null, participantCount: 3 })).toBeNull();
    expect(minimumLabel({ minParticipants: 11, participantCount: 6 })).toBe('6 / 11 needed');
    expect(minimumLabel({ minParticipants: 6, participantCount: 6 })).toBe('Minimum reached');
  });

  it('validates bounds, capacity, 3-hour lock and edit limits', () => {
    expect(validateListing(filled, now)).toEqual({});
    expect(toCreateInput(filled).minParticipants).toBe(6);
    expect('minParticipants' in toCreateInput({ ...filled, minParticipants: '' })).toBe(false);

    expect(validateListing({ ...filled, minParticipants: '1' }, now).minParticipants).toMatch(/2–100/);
    expect(validateListing({ ...filled, minParticipants: '12' }, now).minParticipants).toMatch(/higher than the capacity/);
    expect(validateListing({ ...filled, date: '2026-12-24', time: '14:30' }, now).minParticipants).toMatch(/less than 3 hours/);

    const joinedRules: MinParticipantsRules = {
      initial: 6,
      initialStart: '2026-12-25T18:00:00+03:00',
      someoneJoined: true,
    };
    // Lowering is allowed; raising after someone joined is refused.
    expect(validateListing({ ...filled, minParticipants: '4' }, now, joinedRules)).toEqual({});
    expect(validateListing({ ...filled, minParticipants: '8' }, now, joinedRules).minParticipants).toMatch(/cannot be raised/);
    expect(toUpdateInput(filled, { ...filled, minParticipants: '' })).toEqual({ minParticipants: null });

    const lockedRules: MinParticipantsRules = {
      initial: 6,
      initialStart: '2026-12-24T14:00:00+03:00',
      someoneJoined: false,
    };
    expect(validateListing({ ...filled, minParticipants: '4' }, now, lockedRules).minParticipants).toMatch(/less than 3 hours/);
    expect(validateListing({ ...filled, minParticipants: '' }, now, lockedRules).minParticipants).toMatch(/less than 3 hours/);
  });
});

describe('minimum participants UI (#171)', () => {
  it('submits minParticipants from ListingForm and shows helper text', async () => {
    const created = listing('organizer', me, {
      status: 'open',
      startTime: '2099-01-04T09:00:00+03:00',
      capacity: 11,
      placesLeft: 10,
      participantCount: 1,
      minParticipants: 6,
      exactLocation: { lat: 41.1, lng: 29.1, address: 'Main gate' },
    });
    const backend = fakeApi({
      ...base,
      ...organizerRoutes,
      [`POST ${api}/listings`]: { status: 201, body: created },
      [`GET ${listingPath}`]: { status: 200, body: created },
    });
    await renderRouter('./src/app', { initialUrl: '/listings/new' });
    expect(
      await screen.findByText('If fewer people have joined 3 hours before the start, the activity is cancelled automatically.'),
    ).toBeVisible();

    await fireEvent.changeText(screen.getByLabelText('Title'), 'Match night');
    await fireEvent.press(await screen.findByRole('button', { name: 'Hiking' }));
    await fireEvent.changeText(screen.getByLabelText('Description'), 'Bring turf shoes.');
    await fireEvent.changeText(screen.getByLabelText('Date'), '2099-01-04');
    await fireEvent.changeText(screen.getByLabelText('Start time'), '09:00');
    await fireEvent(screen.getByLabelText('Meeting point map'), 'longPress');
    await fireEvent.changeText(screen.getByLabelText('Meeting point description'), 'Main gate');
    await fireEvent.changeText(screen.getByLabelText('Capacity (including you)'), '11');
    await fireEvent.changeText(screen.getByLabelText('Minimum participants (optional)'), '6');
    await fireEvent.press(screen.getByRole('button', { name: 'Publish activity' }));

    expect(await screen.findByText('1 / 6 needed')).toBeVisible();
    expect(backend.callsTo('POST', `${api}/listings`)[0]?.body).toMatchObject({
      capacity: 11,
      minParticipants: 6,
    });
  });

  it('prevents raising minParticipants in edit when someone has joined', async () => {
    const joinedListing = listing('organizer', me, {
      status: 'open',
      startTime: '2099-01-04T09:00:00+03:00',
      capacity: 11,
      placesLeft: 7,
      participantCount: 4,
      minParticipants: 6,
      exactLocation: { lat: 41.1, lng: 29.1, address: 'Main gate' },
    });
    const backend = fakeApi({
      ...base,
      [`GET ${listingPath}`]: { status: 200, body: joinedListing },
    });
    await renderRouter('./src/app', { initialUrl: `/listings/${listingId}/edit` });

    const minInput = await screen.findByLabelText('Minimum participants (optional)');
    expect(minInput).toHaveDisplayValue('6');
    await fireEvent.changeText(minInput, '8');
    await fireEvent.press(screen.getByRole('button', { name: 'Save changes' }));
    expect(await screen.findByText(/cannot be raised after someone has joined/)).toBeVisible();
    expect(backend.callsTo('PATCH', listingPath)).toHaveLength(0);
  });

  it('locks minParticipants in edit within 3 hours of start', async () => {
    const soonListing = listing('organizer', me, {
      status: 'open',
      startTime: new Date(Date.now() + 90 * 60 * 1000).toISOString(),
      capacity: 11,
      placesLeft: 7,
      participantCount: 4,
      minParticipants: 6,
      exactLocation: { lat: 41.1, lng: 29.1, address: 'Main gate' },
    });
    fakeApi({
      ...base,
      [`GET ${listingPath}`]: { status: 200, body: soonListing },
    });
    await renderRouter('./src/app', { initialUrl: `/listings/${listingId}/edit` });
    expect(await screen.findByText('Cannot be changed less than 3 hours before the start.')).toBeVisible();
    expect(screen.getByLabelText('Minimum participants (optional)')).toHaveProp('editable', false);
  });

  it('shows minimum progress on listing cards', async () => {
    jest.mocked(getItemAsync).mockResolvedValueOnce(null);
    const items = [
      summary('l1', 'Football match', { capacity: 11, placesLeft: 5, participantCount: 6, minParticipants: 11 }),
      summary('l2', 'Board games', { capacity: 6, placesLeft: 1, participantCount: 5, minParticipants: 4 }),
    ];
    fakeApi({
      [`GET ${api}/categories`]: { status: 200, body: { items: [] } },
      [`GET ${api}/listings?page=1&pageSize=20`]: { status: 200, body: { page: 1, pageSize: 20, totalItems: 2, items } },
    });
    await renderRouter('./src/app', { initialUrl: '/' });

    const football = await screen.findByRole('link', { name: 'Football match' });
    expect(within(football).getByText('· 6 / 11 needed')).toBeVisible();
    const games = screen.getByRole('link', { name: 'Board games' });
    expect(within(games).getByText('· Minimum reached')).toBeVisible();
  });

  it('shows automatic cancellation reason on cancelled listing detail', async () => {
    fakeApi({
      [`GET ${api}/users/me`]: { status: 200, body: session.user },
      [`GET ${listingPath}`]: {
        status: 200,
        body: listing('none', ece, {
          status: 'cancelled',
          minParticipants: 11,
          participantCount: 6,
          cancelledAt: '2030-01-04T06:00:00+03:00',
          cancelReason: 'Not enough participants',
        }),
      },
    });
    await renderRouter('./src/app', { initialUrl: `/activity/${listingId}` });
    expect(await screen.findByText('This activity was cancelled automatically: Not enough participants.')).toBeVisible();
    expect(screen.getByText('Minimum: 11 people')).toBeVisible();
  });
});
