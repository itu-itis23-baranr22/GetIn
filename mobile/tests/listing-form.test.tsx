import { fireEvent } from '@testing-library/react-native';
import { renderRouter, screen } from 'expo-router/testing-library';
import { getItemAsync } from 'expo-secure-store';
import {
  EMPTY_LISTING,
  fromIso,
  toCreateInput,
  toIso,
  toUpdateInput,
  validateListing,
  type ListingFormValues,
} from '../src/listing-form';
import { fakeApi } from './fakeApi';
import { validationProblem } from './fixtures/problems';
import { listing, listingId, me, session } from './fixtures/ratings';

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
const climbing = { id: '40000000-0000-4000-8000-000000000002', name: 'Climbing', description: '' };
const itu = { id: 'u-itu', name: 'İstanbul Teknik Üniversitesi', domains: ['itu.edu.tr'] };

const base = {
  [`GET ${api}/users/me`]: { status: 200, body: session.user },
  [`GET ${api}/categories`]: { status: 200, body: { items: [hiking, climbing] } },
  [`GET ${api}/universities`]: { status: 200, body: { items: [itu] } },
};

const mine = (overrides = {}) => listing('organizer', me, {
  status: 'open',
  startTime: '2099-01-04T09:00:00+03:00',
  exactLocation: { lat: 41.2, lng: 29.0, address: 'Main gate' },
  ...overrides,
});
const organizerRoutes = {
  [`GET ${listingPath}/join-requests?status=pending&status=waitlisted&status=offered&pageSize=100`]: {
    status: 200, body: { page: 1, pageSize: 100, totalItems: 0, items: [] },
  },
  [`GET ${listingPath}/participants`]: { status: 200, body: { organizer: me, items: [] } },
  [`GET ${listingPath}/messages?limit=100`]: {
    status: 200, body: { items: [], nextCursor: null, syncedAt: '2030-01-02T11:00:00+03:00' },
  },
};

describe('listing form rules', () => {
  const filled: ListingFormValues = {
    ...EMPTY_LISTING,
    title: 'Morning hike',
    categoryId: hiking.id,
    description: 'Easy forest loop.',
    date: '2099-01-04',
    time: '09:00',
    point: { lat: 41.1, lng: 29.1 },
    address: 'Main gate',
  };

  it('converts between Istanbul day and time and ISO 8601', () => {
    expect(toIso('2099-01-04', '09:00')).toBe('2099-01-04T09:00:00+03:00');
    expect(fromIso('2099-01-04T06:00:00Z')).toEqual({ date: '2099-01-04', time: '09:00' });
  });

  it('reports every missing or out-of-range field', () => {
    const errors = validateListing({ ...EMPTY_LISTING, title: 'ab', capacity: '1', durationMinutes: '10', audience: 'one_university' });
    expect(Object.keys(errors).sort()).toEqual(
      ['address', 'capacity', 'categoryId', 'date', 'description', 'durationMinutes', 'point', 'time', 'title', 'universityId'].sort(),
    );
    expect(validateListing({ ...filled, date: '2000-01-01' }, new Date('2026-12-10T12:00:00Z')).time).toBe('The start time must be in the future.');
    expect(validateListing({ ...filled, costType: 'estimated', costAmount: '' }).costAmount).toBe('Enter the estimated cost per person.');
    expect(validateListing({ ...filled, durationMinutes: '30.5' }).durationMinutes).toBe(
      'Duration must be a whole number of minutes (15–1440).',
    );
    expect(validateListing({ ...filled, capacity: '4.5' }).capacity).toBe(
      'Capacity must be a whole number of people (2–100, including you).',
    );
    expect(validateListing({ ...filled, minParticipants: '2.5' }).minParticipants).toBe(
      'The minimum must be a whole number of people (at least 2, including you).',
    );
    expect(validateListing(filled)).toEqual({});
  });

  it('checks the optional minimum number of participants (#171)', () => {
    const now = new Date('2099-01-04T03:00:00Z'); // başlangıca tam 3 saat var
    const minimum = (minParticipants: string, at = now, initial = EMPTY_LISTING) =>
      validateListing({ ...filled, capacity: '8', minParticipants }, at, initial).minParticipants;
    expect([minimum(''), minimum('2'), minimum('8')]).toEqual([undefined, undefined, undefined]);
    expect(minimum('1')).toBe('The minimum must be at least 2 people, including you.');
    expect(minimum('two')).toBe('The minimum must be at least 2 people, including you.');
    expect(minimum('9')).toBe('The minimum cannot be higher than the capacity.');

    const late = new Date(now.getTime() + 1000);
    const saved = { ...filled, minParticipants: '5' };
    const locked = 'The minimum can only be set or changed until 3 hours before the start.';
    expect(minimum('5', late)).toBe(locked);
    expect(minimum('5', late, saved)).toBeUndefined();
    expect(minimum('4', late, saved)).toBe(locked);
    expect(minimum('', late, saved)).toBe(locked);
  });

  it('sends the minimum only when it is set, changed or removed (#171)', () => {
    const saved = { ...filled, minParticipants: '5' };
    expect(toCreateInput(filled)).not.toHaveProperty('minParticipants');
    expect(toCreateInput(saved).minParticipants).toBe(5);
    expect(toUpdateInput(saved, { ...saved, minParticipants: '4' })).toEqual({ minParticipants: 4 });
    expect(toUpdateInput(saved, { ...saved, minParticipants: '' })).toEqual({ minParticipants: null });
  });

  it('sends only the fields that changed when editing', () => {
    expect(toUpdateInput(filled, filled)).toEqual({});
    expect(toUpdateInput(filled, { ...filled, title: ' Sunset hike ', costType: 'estimated', costAmount: '12,5' })).toEqual({
      title: 'Sunset hike',
      cost: { type: 'estimated', amountPerPerson: 12.5 },
    });
    expect(toUpdateInput(filled, { ...filled, audience: 'one_university', universityId: itu.id })).toEqual({
      audience: 'one_university',
      restrictedUniversityId: itu.id,
    });
    expect(toCreateInput(filled).requirements).toBeNull();
  });
});

describe('create', () => {
  it('points out invalid fields before sending anything (US-09)', async () => {
    const backend = fakeApi({ ...base });
    await renderRouter('./src/app', { initialUrl: '/listings/new' });
    await fireEvent.press(await screen.findByRole('button', { name: 'Publish activity' }));
    expect(await screen.findByText('Check the highlighted fields.')).toBeVisible();
    expect(screen.getByText('Choose a category.')).toBeVisible();
    expect(screen.getByText('Choose the meeting point: use your location or long-press the map.')).toBeVisible();
    expect(backend.callsTo('POST', `${api}/listings`)).toHaveLength(0);
  });

  it('publishes a listing and opens it (US-09)', async () => {
    const backend = fakeApi({
      ...base,
      ...organizerRoutes,
      [`POST ${api}/listings`]: { status: 201, body: mine() },
      [`GET ${listingPath}`]: { status: 200, body: mine() },
    });
    await renderRouter('./src/app', { initialUrl: '/listings/new' });
    await fireEvent.changeText(await screen.findByLabelText('Title'), ' Morning hike ');
    await fireEvent.press(await screen.findByRole('button', { name: 'Hiking' }));
    await fireEvent.changeText(screen.getByLabelText('Description'), 'Easy forest loop.');
    await fireEvent.changeText(screen.getByLabelText('Date'), '2099-01-04');
    await fireEvent.changeText(screen.getByLabelText('Start time'), '09:00');
    await fireEvent(screen.getByLabelText('Meeting point map'), 'longPress');
    await fireEvent.changeText(screen.getByLabelText('Meeting point description'), 'Main gate');
    await fireEvent.press(screen.getByRole('button', { name: 'Estimated cost' }));
    await fireEvent.changeText(screen.getByLabelText('Estimated cost per person (TRY)'), '50');
    await fireEvent.press(screen.getByRole('button', { name: 'Students of one university' }));
    await fireEvent.press(await screen.findByRole('button', { name: itu.name }));
    await fireEvent.press(screen.getByRole('button', { name: 'Publish activity' }));

    expect(await screen.findByRole('header', { name: 'Manage' })).toBeVisible();
    expect(backend.callsTo('POST', `${api}/listings`)[0]?.body).toEqual({
      title: 'Morning hike',
      categoryId: hiking.id,
      description: 'Easy forest loop.',
      startTime: '2099-01-04T09:00:00+03:00',
      durationMinutes: 120,
      location: { lat: 41.1, lng: 29.1, address: 'Main gate' },
      capacity: 8,
      difficulty: 'beginner',
      requirements: null,
      cost: { type: 'estimated', amountPerPerson: 50 },
      joinMode: 'approval_required',
      audience: 'one_university',
      restrictedUniversityId: itu.id,
    });
  });

  it('shows the server’s field errors next to the fields', async () => {
    fakeApi({
      ...base,
      [`POST ${api}/listings`]: validationProblem(`${api}/listings`, {
        field: 'body.location.address', code: 'too_long', message: 'Address is too long.',
      }),
    });
    await renderRouter('./src/app', { initialUrl: '/listings/new' });
    await fireEvent.changeText(await screen.findByLabelText('Title'), 'Morning hike');
    await fireEvent.press(await screen.findByRole('button', { name: 'Hiking' }));
    await fireEvent.changeText(screen.getByLabelText('Description'), 'Easy forest loop.');
    await fireEvent.changeText(screen.getByLabelText('Date'), '2099-01-04');
    await fireEvent.changeText(screen.getByLabelText('Start time'), '09:00');
    await fireEvent.press(screen.getByRole('button', { name: 'Use my location' }));
    expect(await screen.findByText('41.01510, 28.97950')).toBeVisible();
    await fireEvent.changeText(screen.getByLabelText('Meeting point description'), 'Main gate');
    await fireEvent.press(screen.getByRole('button', { name: 'Publish activity' }));
    expect(await screen.findByText('Address is too long.')).toBeVisible();
    expect(screen.getByText('Check the highlighted fields.')).toBeVisible();
  });

  it('shows server field errors on audience selection', async () => {
    fakeApi({
      ...base,
      [`POST ${api}/listings`]: validationProblem(`${api}/listings`, {
        field: 'body.audience', code: 'value_error', message: 'Verify your student status first.',
      }),
    });
    await renderRouter('./src/app', { initialUrl: '/listings/new' });
    await fireEvent.changeText(await screen.findByLabelText('Title'), 'Morning hike');
    await fireEvent.press(await screen.findByRole('button', { name: 'Hiking' }));
    await fireEvent.changeText(screen.getByLabelText('Description'), 'Easy forest loop.');
    await fireEvent.changeText(screen.getByLabelText('Date'), '2099-01-04');
    await fireEvent.changeText(screen.getByLabelText('Start time'), '09:00');
    await fireEvent.press(screen.getByRole('button', { name: 'Use my location' }));
    expect(await screen.findByText('41.01510, 28.97950')).toBeVisible();
    await fireEvent.changeText(screen.getByLabelText('Meeting point description'), 'Main gate');
    await fireEvent.press(screen.getByRole('button', { name: 'Publish activity' }));
    expect(await screen.findByText('Verify your student status first.')).toBeVisible();
  });
});

describe('minimum participants (#171)', () => {
  const open = (extra: object) => {
    fakeApi({ ...base, ...organizerRoutes, [`GET ${listingPath}`]: { status: 200, body: mine(extra) } });
    return renderRouter('./src/app', { initialUrl: `/activity/${listingId}` });
  };

  it('shows how many people are still needed', async () => {
    await open({ capacity: 14, minParticipants: 11, participantCount: 6 });
    expect(await screen.findByText('6 / 11 needed')).toBeVisible();
    expect(screen.getByText(/cancelled automatically/)).toBeVisible();
  });

  it('shows that the minimum is reached, also when the server sends no count', async () => {
    await open({ capacity: 14, placesLeft: 3, minParticipants: 11 });
    expect(await screen.findByText('11 joined, minimum reached')).toBeVisible();
    expect(screen.queryByText(/cancelled automatically/)).toBeNull();
  });

  it('shows why an activity was cancelled', async () => {
    await open({ status: 'cancelled', minParticipants: 11, participantCount: 6, cancelReason: 'Not enough participants' });
    expect(await screen.findByText('Reason: Not enough participants')).toBeVisible();
    expect(screen.queryByText('6 / 11 needed')).toBeNull();
  });

  it('shows the server’s answer when the minimum is raised after someone joined', async () => {
    const backend = fakeApi({
      ...base, ...organizerRoutes,
      [`GET ${listingPath}`]: { status: 200, body: mine({ minParticipants: 4 }) },
      [`PATCH ${listingPath}`]: validationProblem(listingPath, {
        field: 'body.minParticipants', code: 'cannot_raise', message: 'The minimum cannot be raised after someone has joined.',
      }),
    });
    await renderRouter('./src/app', { initialUrl: `/listings/${listingId}/edit` });
    const field = await screen.findByLabelText('Minimum participants (optional)');
    expect(field).toHaveDisplayValue('4');
    await fireEvent.changeText(field, '6');
    await fireEvent.press(screen.getByRole('button', { name: 'Save changes' }));
    expect(await screen.findByText('The minimum cannot be raised after someone has joined.')).toBeVisible();
    expect(backend.callsTo('PATCH', listingPath)[0]?.body).toEqual({ minParticipants: 6 });
  });
});

describe('organizer', () => {
  it('edits a listing and sends only the changed fields (US-10)', async () => {
    const backend = fakeApi({
      ...base,
      ...organizerRoutes,
      [`GET ${listingPath}`]: { status: 200, body: mine() },
      [`PATCH ${listingPath}`]: { status: 200, body: mine({ title: 'Sunset hike' }) },
    });
    await renderRouter('./src/app', { initialUrl: `/activity/${listingId}` });
    await fireEvent.press(await screen.findByRole('button', { name: 'Edit activity' }));
    const title = await screen.findByLabelText('Title');
    expect(title).toHaveDisplayValue('Belgrad Ormanı sabah yürüyüşü');
    expect(screen.getByLabelText('Meeting point description')).toHaveDisplayValue('Main gate');
    expect(screen.getByLabelText('Start time')).toHaveDisplayValue('09:00');

    backend.set(`GET ${listingPath}`, { status: 200, body: mine({ title: 'Sunset hike' }) });
    await fireEvent.changeText(title, 'Sunset hike');
    await fireEvent.press(screen.getByRole('button', { name: 'Save changes' }));

    expect(await screen.findByText('Sunset hike')).toBeVisible();
    expect(backend.callsTo('PATCH', listingPath).map((call) => call.body)).toEqual([{ title: 'Sunset hike' }]);
  });

  it('cancels a listing with a reason after confirming (US-11)', async () => {
    const backend = fakeApi({
      ...base,
      ...organizerRoutes,
      [`GET ${listingPath}`]: { status: 200, body: mine() },
      [`POST ${listingPath}/cancel`]: {
        status: 200, body: { listing: mine({ status: 'cancelled' }), lateCancellation: false, notifiedUsers: 3 },
      },
    });
    await renderRouter('./src/app', { initialUrl: `/activity/${listingId}` });
    await fireEvent.press(await screen.findByRole('button', { name: 'Cancel activity' }));
    expect(screen.getByText('Cancel this activity? Everyone who joined or asked to join is notified.')).toBeVisible();
    await fireEvent.press(screen.getByRole('button', { name: 'Keep it' }));
    expect(backend.callsTo('POST', `${listingPath}/cancel`)).toHaveLength(0);

    await fireEvent.press(screen.getByRole('button', { name: 'Cancel activity' }));
    await fireEvent.changeText(screen.getByLabelText('Reason for cancelling (optional)'), ' Storm warning ');
    backend.set(`GET ${listingPath}`, { status: 200, body: mine({ status: 'cancelled' }) });
    await fireEvent.press(screen.getByRole('button', { name: 'Yes, cancel activity' }));

    expect(await screen.findByText('The activity is cancelled. 3 people were notified.')).toBeVisible();
    expect(backend.callsTo('POST', `${listingPath}/cancel`)[0]?.body).toEqual({ reason: 'Storm warning' });
    expect(screen.queryByRole('button', { name: 'Edit activity' })).toBeNull();
  });

  it('warns that cancelling within 24 hours is a late cancellation', async () => {
    fakeApi({
      ...base,
      ...organizerRoutes,
      [`GET ${listingPath}`]: { status: 200, body: mine({ startTime: new Date(Date.now() + 2 * 3600_000).toISOString() }) },
    });
    await renderRouter('./src/app', { initialUrl: `/activity/${listingId}` });
    await fireEvent.press(await screen.findByRole('button', { name: 'Cancel activity' }));
    expect(screen.getByText(/this counts as a late cancellation/)).toBeVisible();
  });
});
