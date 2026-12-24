import { act, fireEvent } from '@testing-library/react-native';
import { renderRouter, screen } from 'expo-router/testing-library';
import { Alert } from 'react-native';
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
  return { id, author, body, moderationStatus: 'visible', deleted: false, deletedBy: null, createdAt: at, updatedAt: at, ...extra };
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

/** Silme düğmesine basar ve açılan onay penceresinde `answer` düğmesini seçer. */
async function pressDelete(body: string, answer: 'Delete' | 'Keep it') {
  const popup = jest.spyOn(Alert, 'alert').mockImplementation(() => undefined);
  await fireEvent.press(await screen.findByRole('button', { name: `Delete message: ${body}` }));
  expect(popup).toHaveBeenCalledTimes(1);
  const [title, text, buttons] = popup.mock.calls[0]!;
  popup.mockRestore();
  await act(async () => buttons?.find((button) => button.text === answer)?.onPress?.());
  return { title, text };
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

  // Onay penceresinde vazgeçilirse istek gitmez.
  await pressDelete('Sounds good', 'Keep it');
  expect(backend.callsTo('DELETE', `${listingPath}/messages/m2`)).toHaveLength(0);
  expect((await pressDelete('Sounds good', 'Delete')).title).toBe('Delete your message?');
  expect(await screen.findByText('You deleted this message.')).toBeVisible();
  expect(screen.queryByText('Sounds good')).toBeNull();
  expect(screen.getByText('Meet at the gate?')).toBeVisible();
});

it('lets the organizer delete any message', async () => {
  const backend = setup('organizer', [message('m1', mertAuthor, 'Spam spam')], {
    [`DELETE ${listingPath}/messages/m1`]: { status: 204 },
  });
  await renderRouter('./src/app', { initialUrl: `/activity/${listingId}` });
  expect((await pressDelete('Spam spam', 'Delete')).title).toBe('Delete this message from Mert Demir?');
  expect(await screen.findByText('This message was deleted by the organizer.')).toBeVisible();
  expect(screen.queryByText('Spam spam')).toBeNull();
  expect(backend.callsTo('DELETE', `${listingPath}/messages/m1`)).toHaveLength(1);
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

it('closes the board with the server reason when removed for repeated flagged messages', async () => {
  const detail = 'Your message was rejected and you were removed from this activity after repeated flagged messages.';
  setup('participant', [message('m1', mertAuthor, 'Earlier')], {
    [`POST ${listingPath}/messages`]: problemResponse(`${listingPath}/messages`, 403, 'REMOVED_FOR_FLAGGED_MESSAGES', 'Removed from activity', detail),
  });
  await renderRouter('./src/app', { initialUrl: `/activity/${listingId}` });
  expect(await screen.findByText('Earlier')).toBeVisible();
  await fireEvent.changeText(screen.getByLabelText('New message'), 'Spam');
  await fireEvent.press(screen.getByRole('button', { name: 'Send' }));
  expect(await screen.findByText(detail)).toBeVisible();
  expect(screen.queryByText('Earlier')).toBeNull();
});

it('shows an error and keeps the board open when an organizer message is rejected', async () => {
  const detail = 'Your message was rejected after repeated flagged messages.';
  setup('organizer', [message('m1', mertAuthor, 'Earlier')], {
    [`POST ${listingPath}/messages`]: problemResponse(`${listingPath}/messages`, 403, 'MESSAGE_REJECTED', 'Message rejected', detail),
  });
  await renderRouter('./src/app', { initialUrl: `/activity/${listingId}` });
  expect(await screen.findByText('Earlier')).toBeVisible();
  await fireEvent.changeText(screen.getByLabelText('New message'), 'Spam');
  await fireEvent.press(screen.getByRole('button', { name: 'Send' }));
  expect(await screen.findByText(detail)).toBeVisible();
  expect(screen.getByText('Earlier')).toBeVisible();
});

it('hides delete after the time window and explains a late attempt (#164)', async () => {
  const path = `${listingPath}/messages/m3`;
  const detail = 'Messages can only be deleted within 3 hours after they are sent.';
  setup('participant', [
    message('m1', meAuthor, 'Old', { canDelete: true, deletableUntil: new Date(Date.now() - 1000).toISOString() }),
    message('m2', meAuthor, 'Refused', { canDelete: false, deletableUntil: null }),
    message('m3', meAuthor, 'New', { canDelete: true, deletableUntil: new Date(Date.now() + 60_000).toISOString() }),
  ], { [`DELETE ${path}`]: problemResponse(path, 403, 'DELETE_WINDOW_PASSED', 'Too late to delete', detail) });
  await renderRouter('./src/app', { initialUrl: `/activity/${listingId}` });
  await screen.findByRole('button', { name: 'Delete message: New' });
  expect(screen.queryByRole('button', { name: 'Delete message: Old' })).toBeNull();
  expect(screen.queryByRole('button', { name: 'Delete message: Refused' })).toBeNull();

  await pressDelete('New', 'Delete');
  expect(await screen.findByText(detail)).toBeVisible();
  expect(screen.getByText('New')).toBeVisible();
  expect(screen.queryByRole('button', { name: 'Delete message: New' })).toBeNull();
});

it('shows who deleted a message and drops hidden ones without a trace', async () => {
  jest.useFakeTimers();
  const backend = setup('participant', [
    message('m1', mertAuthor, null, { deleted: true, deletedBy: 'author' }),
    message('m2', mertAuthor, 'Will go'),
    message('m3', meAuthor, 'Flagged', { moderationStatus: 'under_review' }),
  ]);
  await renderRouter('./src/app', { initialUrl: `/activity/${listingId}` });
  expect(await screen.findByText('This message was deleted.')).toBeVisible();

  const later = '2030-01-02T10:30:00+03:00';
  backend.set(`GET ${listingPath}/messages?after=m3&limit=100`, page([]));
  backend.set(`GET ${listingPath}/messages?changedSince=2030-01-02T07%3A59%3A55.000Z&limit=100`, page([
    message('m2', mertAuthor, null, { deleted: true, deletedBy: 'organizer', updatedAt: later }),
    message('m3', meAuthor, null, { deleted: true, moderationStatus: 'under_review', updatedAt: later }),
  ]));
  await act(async () => {
    jest.advanceTimersByTime(POLL_INTERVAL_MS);
  });
  expect(await screen.findByText('This message was deleted by the organizer.')).toBeVisible();
  expect(screen.queryByText('Will go')).toBeNull();
  expect(screen.queryByText('Flagged')).toBeNull();
  expect(screen.queryByText('This message is being reviewed by the moderators.')).toBeNull();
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
