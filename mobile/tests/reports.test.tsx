import { fireEvent } from '@testing-library/react-native';
import { renderRouter, screen } from 'expo-router/testing-library';
import { getItemAsync } from 'expo-secure-store';
import type { BoardMessage } from '../src/api/types';
import { fakeApi } from './fakeApi';
import { problemResponse, validationProblem } from './fixtures/problems';
import { ece, listing, listingId, me, mert, mertProfile, session } from './fixtures/ratings';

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
const reports = `POST ${api}/reports`;
const created = { status: 201, body: { id: 'r1', status: 'open', createdAt: '2030-01-02T10:00:00+03:00' } };
const THANKS = 'Thank you. Moderators will review your report.';

function message(id: string, author: BoardMessage['author'], body: string | null): BoardMessage {
  const at = '2030-01-02T10:00:00+03:00';
  return {
    id, author, body, moderationStatus: body === null ? 'removed' : 'visible',
    deleted: false, createdAt: at, updatedAt: at, canDelete: false, deletableUntil: null,
  };
}

function setup(role: 'none' | 'participant' | 'organizer', extra: Record<string, unknown> = {}) {
  const viewer = {
    role,
    joinRequestId: role === 'participant' ? 'j1' : null,
    joinRequestStatus: role === 'participant' ? ('approved' as const) : null,
  };
  return fakeApi({
    [`GET ${api}/users/me`]: { status: 200, body: session.user },
    [`GET ${listingPath}`]: {
      status: 200,
      body: listing(role, role === 'organizer' ? me : ece, { status: 'open', startTime: '2099-01-04T09:00:00+03:00', viewer }),
    },
    [`GET ${listingPath}/join-requests?status=pending&status=waitlisted&status=offered&pageSize=100`]: {
      status: 200, body: { page: 1, pageSize: 100, totalItems: 0, items: [] },
    },
    [`GET ${listingPath}/participants`]: { status: 200, body: { organizer: me, items: [] } },
    [`GET ${listingPath}/messages?limit=100`]: {
      status: 200,
      body: {
        items: [
          message('m1', { id: mert.id, displayName: mert.displayName }, 'Buy cheap tickets'),
          message('m2', { id: me.id, displayName: me.displayName }, 'My own message'),
          message('m3', { id: mert.id, displayName: mert.displayName }, null),
        ],
        nextCursor: null,
        syncedAt: '2030-01-02T11:00:00+03:00',
      },
    },
    ...extra,
  } as never);
}

const openActivity = () => renderRouter('./src/app', { initialUrl: `/activity/${listingId}` });
const press = async (name: string) => fireEvent.press(await screen.findByRole('button', { name }));

it('reports a listing with a reason and a trimmed comment (US-29-S1)', async () => {
  const backend = setup('none', { [reports]: created });
  await openActivity();
  await press('Report listing');

  await press('Send report');
  expect(screen.getByText('Choose a reason.')).toBeVisible();
  expect(backend.callsTo('POST', `${api}/reports`)).toHaveLength(0);

  await press('Fake listing');
  expect(screen.queryByText('Choose a reason.')).toBeNull();
  await fireEvent.changeText(screen.getByLabelText('Report details'), '  This place does not exist  ');
  await press('Send report');

  expect(await screen.findByText(THANKS)).toBeVisible();
  expect(backend.callsTo('POST', `${api}/reports`)[0]?.body).toEqual({
    targetType: 'listing', targetId: listingId, reason: 'fake_listing', comment: 'This place does not exist',
  });
  expect(screen.queryByRole('button', { name: 'Report listing' })).toBeNull();
});

it('tells the user when the item was already reported (US-29-S2)', async () => {
  setup('none', {
    [reports]: problemResponse(`${api}/reports`, 409, 'ALREADY_EXISTS', 'Already reported', 'Your report has already been received.'),
  });
  await openActivity();
  await press('Report listing');
  await press('Spam');
  await press('Send report');
  expect(await screen.findByText('You have already reported this. Your report has already been received.')).toBeVisible();
  expect(screen.queryByText('Your report has already been received.')).toBeNull();
  expect(screen.queryByRole('button', { name: 'Send report' })).toBeNull();
});

it('keeps the form open after an error so the user can try again', async () => {
  const backend = setup('none', {
    [reports]: validationProblem(`${api}/reports`, { field: 'targetId', code: 'own_content', message: 'You cannot report your own content.' }),
  });
  await openActivity();
  await press('Report listing');
  await press('Other');
  await press('Send report');
  expect(await screen.findByText('You cannot report your own content.')).toBeVisible();

  backend.set(reports, created);
  await press('Send report');
  expect(await screen.findByText(THANKS)).toBeVisible();
  expect(backend.callsTo('POST', `${api}/reports`)[1]?.body).toMatchObject({ reason: 'other', comment: null });
});

it('checks the comment length and clears the form when cancelled', async () => {
  const backend = setup('none');
  await openActivity();
  await press('Report listing');
  await press('Harassment');
  await fireEvent.changeText(screen.getByLabelText('Report details'), 'a'.repeat(501));
  await press('Send report');
  expect(screen.getByText('Details must be at most 500 characters.')).toBeVisible();
  expect(backend.callsTo('POST', `${api}/reports`)).toHaveLength(0);

  await press('Cancel report');
  await press('Report listing');
  expect(screen.getByLabelText('Report details')).toHaveProp('value', '');
});

it('offers reports only for visible messages of other people', async () => {
  const backend = setup('participant', { [reports]: created });
  await openActivity();
  await press('Report message: Buy cheap tickets');
  expect(screen.queryAllByRole('button', { name: /^Report message/ })).toHaveLength(0);
  await press('Spam');
  await press('Send report');
  expect(await screen.findByText(THANKS)).toBeVisible();
  expect(backend.callsTo('POST', `${api}/reports`)[0]?.body).toEqual({
    targetType: 'message', targetId: 'm1', reason: 'spam', comment: null,
  });
});

it('lets the organizer report messages but not their own listing', async () => {
  setup('organizer');
  await openActivity();
  expect(await screen.findByRole('button', { name: 'Report message: Buy cheap tickets' })).toBeVisible();
  expect(screen.queryByRole('button', { name: 'Report listing' })).toBeNull();
});

it('reports a user from the public profile', async () => {
  const backend = setup('none', {
    [`GET ${api}/users/${mert.id}`]: { status: 200, body: mertProfile },
    [reports]: created,
  });
  await renderRouter('./src/app', { initialUrl: `/users/${mert.id}` });
  await press('Report user');
  await press('Unsafe behaviour');
  await press('Send report');
  expect(await screen.findByText(THANKS)).toBeVisible();
  expect(backend.callsTo('POST', `${api}/reports`)[0]?.body).toMatchObject({ targetType: 'user', targetId: mert.id });
});

it('does not offer to report yourself', async () => {
  setup('none', {
    [`GET ${api}/users/${me.id}`]: { status: 200, body: { ...mertProfile, id: me.id, displayName: me.displayName } },
  });
  await renderRouter('./src/app', { initialUrl: `/users/${me.id}` });
  expect(await screen.findByRole('header', { name: me.displayName })).toBeVisible();
  expect(screen.queryByRole('button', { name: /^Report/ })).toBeNull();
});
