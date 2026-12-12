import { fireEvent } from '@testing-library/react-native';
import { renderRouter, screen } from 'expo-router/testing-library';
import { getItemAsync } from 'expo-secure-store';
import { applyDraft, unfilledSummary, type ListingDraft } from '../src/listing-draft';
import { EMPTY_LISTING } from '../src/listing-form';
import { fakeApi } from './fakeApi';
import { problemResponse } from './fixtures/problems';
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
const parse = `${api}/listings/parse-description`;
const hiking = { id: '40000000-0000-4000-8000-000000000001', name: 'Hiking', description: '' };
const text = 'Saturday easy hike in Belgrad Forest for 6 people, about three hours, free.';

const draft: ListingDraft = {
  title: 'Belgrad Forest hike',
  categoryId: hiking.id,
  description: text,
  startDate: '2099-01-04',
  startTimeOfDay: null,
  startTime: null,
  durationMinutes: 180,
  locationQuery: 'Belgrad Forest',
  capacity: 6,
  difficulty: 'beginner',
  cost: { type: 'free', amountPerPerson: null, currency: null },
  unfilledFields: ['startTimeOfDay', 'startTime'],
};

const base = {
  [`GET ${api}/users/me`]: { status: 200, body: session.user },
  [`GET ${api}/categories`]: { status: 200, body: { items: [hiking] } },
  [`GET ${api}/universities`]: { status: 200, body: { items: [] } },
};

describe('draft rules', () => {
  it('writes only the filled values and keeps the organizer’s meeting point text', () => {
    expect(applyDraft(EMPTY_LISTING, draft)).toEqual({
      title: 'Belgrad Forest hike',
      categoryId: hiking.id,
      description: text,
      date: '2099-01-04',
      durationMinutes: '180',
      capacity: '6',
      difficulty: 'beginner',
      costType: 'free',
      costAmount: '',
      address: 'Belgrad Forest',
    });
    const withAddress = { ...EMPTY_LISTING, address: 'Main gate', time: '08:00' };
    const patch = applyDraft(withAddress, { ...draft, cost: { type: 'estimated', amountPerPerson: 40, currency: 'TRY' } });
    expect(patch.address).toBeUndefined();
    expect(patch.time).toBeUndefined();
    expect(patch).toMatchObject({ costType: 'estimated', costAmount: '40' });
  });

  it('names the fields the organizer still has to fill', () => {
    expect(unfilledSummary(draft)).toBe('start time');
    expect(unfilledSummary({ ...draft, unfilledFields: ['locationQuery', 'categoryId', 'startTime'] })).toBe('meeting point, category');
    expect(unfilledSummary({
      ...draft,
      startDate: '2026-12-10',
      startTimeOfDay: '09:00',
      startTime: null,
      unfilledFields: ['startTime'],
    })).toBe('future start time');
    expect(unfilledSummary({ ...draft, unfilledFields: [] })).toBeNull();
  });
});

describe('describe box (US-27)', () => {
  it('fills the form from a description, then publishes after the organizer completes it', async () => {
    const created = listing('organizer', me, { status: 'open', startTime: '2099-01-04T08:30:00+03:00' });
    const backend = fakeApi({
      ...base,
      [`POST ${parse}`]: { status: 200, body: draft },
      [`POST ${api}/listings`]: { status: 201, body: created },
      [`GET ${api}/listings/${listingId}`]: { status: 200, body: created },
    });
    await renderRouter('./src/app', { initialUrl: '/listings/new' });
    await fireEvent.changeText(await screen.findByLabelText('Describe your activity'), `  ${text}  `);
    await fireEvent.press(screen.getByRole('button', { name: 'Fill the form' }));

    expect(await screen.findByText(
      'Form filled. Check it, then add what is missing: start time. Place the meeting point pin on the map.',
    )).toBeVisible();
    expect(backend.callsTo('POST', parse)[0]?.body).toEqual({ text });
    expect(screen.getByLabelText('Title')).toHaveDisplayValue('Belgrad Forest hike');
    expect(screen.getByLabelText('Date')).toHaveDisplayValue('2099-01-04');
    expect(screen.getByLabelText('Start time')).toHaveDisplayValue('');
    expect(screen.getByLabelText('Meeting point description')).toHaveDisplayValue('Belgrad Forest');
    expect(backend.callsTo('POST', `${api}/listings`)).toHaveLength(0);

    await fireEvent.changeText(screen.getByLabelText('Start time'), '08:30');
    await fireEvent(screen.getByLabelText('Meeting point map'), 'longPress');
    await fireEvent.press(screen.getByRole('button', { name: 'Publish activity' }));
    expect(await screen.findByRole('header', { name: 'Manage' })).toBeVisible();
    expect(backend.callsTo('POST', `${api}/listings`)[0]?.body).toMatchObject({
      title: 'Belgrad Forest hike',
      categoryId: hiking.id,
      startTime: '2099-01-04T08:30:00+03:00',
      durationMinutes: 180,
      capacity: 6,
      cost: { type: 'free' },
      location: { lat: 41.1, lng: 29.1, address: 'Belgrad Forest' },
    });
  });

  it('asks for a longer description without calling the server', async () => {
    const backend = fakeApi({ ...base });
    await renderRouter('./src/app', { initialUrl: '/listings/new' });
    await fireEvent.changeText(await screen.findByLabelText('Describe your activity'), 'hike');
    await fireEvent.press(screen.getByRole('button', { name: 'Fill the form' }));
    expect(await screen.findByText('Write 10–1000 characters.')).toBeVisible();
    expect(backend.callsTo('POST', parse)).toHaveLength(0);
  });

  it('keeps the form usable when automatic filling is unavailable (NFR-11)', async () => {
    fakeApi({
      ...base,
      [`POST ${parse}`]: problemResponse(parse, 503, 'SERVICE_UNAVAILABLE', 'Service unavailable',
        'Automatic form filling is not available right now.'),
    });
    await renderRouter('./src/app', { initialUrl: '/listings/new' });
    await fireEvent.changeText(await screen.findByLabelText('Describe your activity'), text);
    await fireEvent.press(screen.getByRole('button', { name: 'Fill the form' }));
    expect(await screen.findByText(
      'Automatic form filling is not available right now. You can still fill in the form yourself.',
    )).toBeVisible();
    expect(screen.getByLabelText('Title')).toHaveDisplayValue('');
  });
});
