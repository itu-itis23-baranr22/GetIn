import { act, fireEvent } from '@testing-library/react-native';
import { renderRouter, screen } from 'expo-router/testing-library';
import { getItemAsync } from 'expo-secure-store';
import type { BoardMessage } from '../src/api/types';
import { fakeApi } from './fakeApi';
import { problemResponse } from './fixtures/problems';
import { ece, listing, listingId, me, mert, session } from './fixtures/ratings';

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
afterEach(() => {
  jest.useRealTimers();
});

// src/components/useMessageBoard.ts POLL_INTERVAL_MS. Uygulama modülü burada import edilmez:
// expo-router test ortamının dışında ikinci bir React kopyası yüklenirdi.
const POLL_INTERVAL_MS = 8_000;
const api = '/api/v1';
const listingPath = `${api}/listings/${listingId}`;
const firstPage = `GET ${listingPath}/messages?limit=100`;

function message(id: string, author: { id: string; displayName: string }, body: string | null, extra: Partial<BoardMessage> = {}): BoardMessage {
  const at = `2030-01-02T10:0${id.slice(-1)}:00+03:00`;
  const mine = author.id === me.id;
  return {
    id, author, body, moderationStatus: 'visible', deleted: false, createdAt: at, updatedAt: at,
    canDelete: mine && body !== null,
    deletableUntil: mine && body !== null ? '2099-01-02T13:00:00+03:00' : null,
    ...extra,
  };
}

const page = (items: BoardMessage[]) => ({ status: 200, body: { items, nextCursor: null, syncedAt: '2030-01-02T11:00:00+03:00' } });

function setup(role: 'organizer' | 'participant', items: BoardMessage[], extra: Record<string, unknown> = {}) {
  const viewer = role === 'organizer'
    ? { role, joinRequestId: null, joinRequestStatus: null }
    : { role, joinRequestId: 'j1', joinRequestStatus: 'approved' as const };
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
    [firstPage]: page(items),
    ...extra,
  } as never);
}

const meAuthor = { id: me.id, displayName: me.displayName };
const mertAuthor = { id: mert.id, displayName: mert.displayName };

it('puts the message composer inside a scroll view with keyboard insets and handled taps', async () => {
  setup('participant', []);
  await renderRouter('./src/app', { initialUrl: `/activity/${listingId}` });

  const input = await screen.findByLabelText('New message');
  const send = screen.getByRole('button', { name: 'Send' });
  let scrollView = input.parent;
  while (scrollView && scrollView.type !== 'RCTScrollView') scrollView = scrollView.parent;

  expect(scrollView?.props).toMatchObject({
    automaticallyAdjustKeyboardInsets: true,
    keyboardShouldPersistTaps: 'handled',
  });
  expect(input.parent?.queryAll((node) => node === send)).toHaveLength(1);
});

it('shows messages, sends a new one and deletes my own (US-23, US-37)', async () => {
  const backend = setup('participant', [
    message('m1', mertAuthor, 'Meet at the gate?'),
    message('m2', meAuthor, 'Sounds good'),
    message('m3', mertAuthor, null, { moderationStatus: 'under_review' }),
  ], {
    [`POST ${listingPath}/messages`]: (body: unknown) => ({
      status: 201, body: message('m4', meAuthor, (body as { body: string }).body),
    }),
    [`DELETE ${listingPath}/messages/m2`]: { status: 204 },
  });
  await renderRouter('./src/app', { initialUrl: `/activity/${listingId}` });

  expect(await screen.findByText('Meet at the gate?')).toBeVisible();
  expect(screen.getByText('This message is being reviewed by the moderators.')).toBeVisible();
  // Katılımcı yalnızca kendi mesajını silebilir.
  expect(screen.queryByRole('button', { name: 'Delete message: Meet at the gate?' })).toBeNull();

  await fireEvent.press(screen.getByRole('button', { name: 'Send' }));
  expect(screen.getByText('Write a message first.')).toBeVisible();

  await fireEvent.changeText(screen.getByLabelText('New message'), '  I will bring water  ');
  await fireEvent.press(screen.getByRole('button', { name: 'Send' }));
  expect(await screen.findByText('I will bring water')).toBeVisible();
  expect(backend.callsTo('POST', `${listingPath}/messages`)[0]?.body).toEqual({ body: 'I will bring water' });

  await fireEvent.press(screen.getByRole('button', { name: 'Delete message: Sounds good' }));
  expect(await screen.findByText('Meet at the gate?')).toBeVisible();
  expect(screen.queryByText('Sounds good')).toBeNull();
});

it('lets the organizer delete any message', async () => {
  const backend = setup('organizer', [message('m1', mertAuthor, 'Spam spam', { canDelete: true, deletableUntil: null })], {
    [`DELETE ${listingPath}/messages/m1`]: { status: 204 },
  });
  await renderRouter('./src/app', { initialUrl: `/activity/${listingId}` });
  await fireEvent.press(await screen.findByRole('button', { name: 'Delete message: Spam spam' }));
  expect(await screen.findByText('No messages yet. Coordinate the details here.')).toBeVisible();
  expect(backend.callsTo('DELETE', `${listingPath}/messages/m1`)).toHaveLength(1);
});

it('hides delete after the window passes and handles DELETE_WINDOW_PASSED (#164)', async () => {
  const expired = new Date(Date.now() - 60_000).toISOString();
  const stillOpen = new Date(Date.now() + 60_000).toISOString();
  setup('participant', [
    message('m1', meAuthor, 'Old message', { canDelete: false, deletableUntil: expired }),
    message('m2', meAuthor, 'Almost expired', { canDelete: true, deletableUntil: stillOpen }),
  ], {
    [`DELETE ${listingPath}/messages/m2`]: problemResponse(
      `${listingPath}/messages/m2`,
      403,
      'DELETE_WINDOW_PASSED',
      'Delete window passed',
      'Messages can only be deleted within 3 hours of sending.',
    ),
  });
  await renderRouter('./src/app', { initialUrl: `/activity/${listingId}` });

  expect(await screen.findByText('Old message')).toBeVisible();
  expect(screen.queryByRole('button', { name: 'Delete message: Old message' })).toBeNull();
  const deleteBtn = screen.getByRole('button', { name: 'Delete message: Almost expired' });
  expect(deleteBtn).toBeVisible();

  await fireEvent.press(deleteBtn);
  expect(await screen.findByText('Messages can only be deleted within 3 hours of sending.')).toBeVisible();
  expect(screen.queryByRole('button', { name: 'Delete message: Almost expired' })).toBeNull();
});

it('automatically hides delete when deletableUntil expires while open (#164)', async () => {
  jest.useFakeTimers();
  jest.setSystemTime(new Date('2030-01-02T12:59:58.000Z'));
  setup('participant', [
    message('m1', meAuthor, 'Expiring soon', { canDelete: true, deletableUntil: '2030-01-02T13:00:00.000Z' }),
  ]);
  await renderRouter('./src/app', { initialUrl: `/activity/${listingId}` });

  expect(await screen.findByRole('button', { name: 'Delete message: Expiring soon' })).toBeVisible();
  await act(async () => {
    jest.advanceTimersByTime(3_000);
  });
  expect(screen.queryByRole('button', { name: 'Delete message: Expiring soon' })).toBeNull();
});

it('closes the board when access is lost', async () => {
  setup('participant', [], {
    [`POST ${listingPath}/messages`]: problemResponse(`${listingPath}/messages`, 403, 'BOARD_ACCESS_DENIED', 'Forbidden', 'You are no longer a participant.'),
  });
  await renderRouter('./src/app', { initialUrl: `/activity/${listingId}` });
  await fireEvent.changeText(await screen.findByLabelText('New message'), 'Hello');
  await fireEvent.press(screen.getByRole('button', { name: 'Send' }));
  expect(await screen.findByText('Only the organizer and approved participants can see the message board.')).toBeVisible();
});

it('picks up new messages by polling', async () => {
  jest.useFakeTimers();
  const backend = setup('participant', [message('m1', mertAuthor, 'First')]);
  await renderRouter('./src/app', { initialUrl: `/activity/${listingId}` });
  expect(await screen.findByText('First')).toBeVisible();

  backend.set(`GET ${listingPath}/messages?after=m1&limit=100`, page([message('m2', mertAuthor, 'Second')]));
  backend.set(`GET ${listingPath}/messages?changedSince=2030-01-02T07%3A59%3A55.000Z&limit=100`, page([]));
  await act(async () => {
    jest.advanceTimersByTime(POLL_INTERVAL_MS);
  });
  expect(await screen.findByText('Second')).toBeVisible();
});
