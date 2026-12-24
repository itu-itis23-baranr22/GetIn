import { fireEvent } from '@testing-library/react-native';
import { renderRouter, screen } from 'expo-router/testing-library';
import { getItemAsync } from 'expo-secure-store';
import { fakeApi } from './fakeApi';
import { problemResponse } from './fixtures/problems';
import { ece, joinRequest, listing, listingId, me, mert, session } from './fixtures/ratings';

jest.setTimeout(30_000);
jest.mock('expo-secure-store', () => ({
  deleteItemAsync: jest.fn(),
  getItemAsync: jest.fn(),
  setItemAsync: jest.fn(),
}));
beforeEach(() => {
  jest.clearAllMocks();
  // Kayıtlı oturum var: ekranlar doğrudan açılır.
  jest.mocked(getItemAsync).mockResolvedValue(session.accessToken);
});

const api = '/api/v1';
const listingPath = `${api}/listings/${listingId}`;
const requestId = '50000000-0000-4000-8000-000000000001';
const me200 = { [`GET ${api}/users/me`]: { status: 200, body: session.user } };
const open = (viewer: Partial<ReturnType<typeof listing>['viewer']> = {}, overrides = {}) => ({
  status: 200,
  body: listing('none', ece, {
    status: 'open',
    startTime: '2099-01-04T09:00:00+03:00',
    ...overrides,
    viewer: { role: 'none', joinRequestId: null, joinRequestStatus: null, ...viewer },
  }),
});

async function openActivity() {
  await renderRouter('./src/app', { initialUrl: `/activity/${listingId}` });
  expect(await screen.findByRole('header', { name: 'Participation' })).toBeVisible();
}

describe('participant', () => {
  it('sends a join request with a message and then sees it waiting (US-18)', async () => {
    const backend = fakeApi({
      ...me200,
      [`GET ${listingPath}`]: open(),
      [`POST ${listingPath}/join-requests`]: { status: 201, body: joinRequest('pending') },
    });
    await openActivity();
    expect(screen.getByText('The organizer approves each request.')).toBeVisible();
    expect(screen.getByText('The exact meeting point is shown once you are approved.')).toBeVisible();

    await fireEvent.changeText(screen.getByLabelText('Message to the organizer (optional)'), '  First hike for me!  ');
    backend.set(`GET ${listingPath}`, open({ role: 'applicant', joinRequestId: requestId, joinRequestStatus: 'pending' }));
    await fireEvent.press(screen.getByRole('button', { name: 'Request to join' }));

    expect(await screen.findByText('Request sent. The organizer will approve or decline it.')).toBeVisible();
    expect(await screen.findByText('Your request is waiting for the organizer’s decision.')).toBeVisible();
    expect(backend.callsTo('POST', `${listingPath}/join-requests`)[0]?.body).toEqual({ message: 'First hike for me!' });
  });

  it('shows the waitlist position and leaves the waitlist (US-20, US-21)', async () => {
    const backend = fakeApi({
      ...me200,
      [`GET ${listingPath}`]: open({ role: 'applicant', joinRequestId: requestId, joinRequestStatus: 'waitlisted' }, { waitlistOnly: true, placesLeft: 0 }),
      [`GET ${api}/users/me/join-requests?status=waitlisted&upcomingOnly=false&pageSize=100`]: {
        status: 200, body: { page: 1, pageSize: 100, totalItems: 1, items: [joinRequest('waitlisted', { waitlistPosition: 2 })] },
      },
      [`POST ${api}/join-requests/${requestId}/withdraw`]: { status: 200, body: { joinRequest: joinRequest('withdrawn'), lastMinuteCancellation: false } },
    });
    await openActivity();
    expect(await screen.findByText('You are #2 on the waitlist.')).toBeVisible();
    expect(screen.getByText('Full · waitlist open')).toBeVisible();

    backend.set(`GET ${listingPath}`, open({ joinRequestId: requestId, joinRequestStatus: 'withdrawn' }, { waitlistOnly: true, placesLeft: 0 }));
    await fireEvent.press(screen.getByRole('button', { name: 'Leave the waitlist' }));
    expect(await screen.findByText('You left the waitlist.')).toBeVisible();
    expect(await screen.findByRole('button', { name: 'Join the waitlist' })).toBeVisible();
  });

  it('accepts an offered place before it expires (US-20)', async () => {
    const backend = fakeApi({
      ...me200,
      [`GET ${listingPath}`]: open({ role: 'applicant', joinRequestId: requestId, joinRequestStatus: 'offered' }),
      [`GET ${api}/users/me/join-requests?status=offered&upcomingOnly=false&pageSize=100`]: {
        status: 200,
        body: { page: 1, pageSize: 100, totalItems: 1, items: [joinRequest('offered', { offer: { offeredAt: '2099-01-02T10:00:00+03:00', expiresAt: '2099-01-03T10:00:00+03:00' } })] },
      },
      [`POST ${api}/join-requests/${requestId}/offer/accept`]: { status: 200, body: joinRequest('approved') },
    });
    await openActivity();
    expect(await screen.findByText(/^Confirm before /)).toBeVisible();

    backend.set(`GET ${listingPath}`, open(
      { role: 'participant', joinRequestId: requestId, joinRequestStatus: 'approved' },
      { exactLocation: { lat: 41.17, lng: 29.05, address: 'Neşet Suyu girişi' } },
    ));
    await fireEvent.press(screen.getByRole('button', { name: "I'm joining" }));
    expect(await screen.findByText('Neşet Suyu girişi')).toBeVisible();
    expect(screen.getByText('You are going.')).toBeVisible();
    expect(backend.callsTo('POST', `${api}/join-requests/${requestId}/offer/accept`)).toHaveLength(1);
  });

  it('warns before leaving within 24 hours and reports a last-minute cancellation (US-21)', async () => {
    const soon = new Date(Date.now() + 2 * 60 * 60 * 1000).toISOString();
    const backend = fakeApi({
      ...me200,
      [`GET ${listingPath}`]: open({ role: 'participant', joinRequestId: requestId, joinRequestStatus: 'approved' }, { startTime: soon }),
      [`POST ${api}/join-requests/${requestId}/withdraw`]: { status: 200, body: { joinRequest: joinRequest('withdrawn'), lastMinuteCancellation: true } },
    });
    await openActivity();
    await fireEvent.press(screen.getByRole('button', { name: 'Leave activity' }));
    expect(screen.getByText(/counts as a last-minute cancellation/)).toBeVisible();

    backend.set(`GET ${listingPath}`, open({ joinRequestId: requestId, joinRequestStatus: 'withdrawn' }, { startTime: soon }));
    await fireEvent.press(screen.getByRole('button', { name: 'Yes, leave' }));
    expect(await screen.findByText('You left the activity. This was recorded as a last-minute cancellation.')).toBeVisible();
  });

  it('shows the current state when the request changed elsewhere (US-18-S2)', async () => {
    const backend = fakeApi({
      ...me200,
      [`GET ${listingPath}`]: open({}, { joinMode: 'open' }),
      [`POST ${listingPath}/join-requests`]: problemResponse(`${listingPath}/join-requests`, 409, 'ALREADY_REQUESTED', 'Conflict', 'You already asked to join this activity.'),
    });
    await openActivity();
    backend.set(`GET ${listingPath}`, open({ role: 'applicant', joinRequestId: requestId, joinRequestStatus: 'pending' }));
    await fireEvent.press(screen.getByRole('button', { name: 'Join' }));
    expect(await screen.findByText('You already asked to join this activity.')).toBeVisible();
    expect(await screen.findByRole('button', { name: 'Withdraw request' })).toBeVisible();
  });

  it('refreshes the listing when an accepted waitlist offer has already expired', async () => {
    const backend = fakeApi({
      ...me200,
      [`GET ${listingPath}`]: open({ role: 'applicant', joinRequestId: requestId, joinRequestStatus: 'offered' }),
      [`GET ${api}/users/me/join-requests?status=offered&upcomingOnly=false&pageSize=100`]: {
        status: 200,
        body: { page: 1, pageSize: 100, totalItems: 1, items: [joinRequest('offered', { offer: { offeredAt: '2099-01-02T10:00:00+03:00', expiresAt: '2099-01-03T10:00:00+03:00' } })] },
      },
      [`POST ${api}/join-requests/${requestId}/offer/accept`]: problemResponse(
        `${api}/join-requests/${requestId}/offer/accept`,
        409,
        'OFFER_EXPIRED',
        'Offer expired',
        'The deadline of this offer passed.',
      ),
    });
    await openActivity();
    backend.set(`GET ${listingPath}`, open({ joinRequestId: requestId, joinRequestStatus: 'expired' }));
    await fireEvent.press(screen.getByRole('button', { name: "I'm joining" }));
    expect(await screen.findByText('The deadline of this offer passed.')).toBeVisible();
    expect(await screen.findByText('Your earlier request or offer expired.')).toBeVisible();
  });

  it('distinguishes automatic moderation removal from organizer removal', async () => {
    fakeApi({
      ...me200,
      [`GET ${listingPath}`]: open({
        joinRequestId: requestId,
        joinRequestStatus: 'removed',
        removalReason: 'Removed after repeated flagged messages.',
      }),
    });
    await openActivity();
    expect(
      screen.getByText('You were removed from this activity after repeated flagged messages.'),
    ).toBeVisible();
    expect(screen.queryByText('The organizer removed you from this activity.')).toBeNull();
  });
});

describe('organizer', () => {
  const pending = joinRequest('pending', { id: 'r1', applicant: mert, message: 'Can I bring my dog?' });
  const participants = (items: unknown[]) => ({ status: 200, body: { organizer: me, items } });

  it('approves and declines requests and removes a participant after confirming (US-19)', async () => {
    const backend = fakeApi({
      ...me200,
      [`GET ${listingPath}`]: open({ role: 'organizer' }),
      [`GET ${listingPath}/join-requests?status=pending&status=waitlisted&status=offered&pageSize=100`]: {
        status: 200, body: { page: 1, pageSize: 100, totalItems: 1, items: [pending] },
      },
      [`GET ${listingPath}/participants`]: participants([]),
      [`POST ${api}/join-requests/r1/approve`]: { status: 200, body: { ...pending, status: 'approved' } },
      [`POST ${api}/join-requests/r1/remove`]: { status: 200, body: { ...pending, status: 'removed' } },
    });
    await renderRouter('./src/app', { initialUrl: `/activity/${listingId}` });
    expect(await screen.findByText('“Can I bring my dog?”')).toBeVisible();
    expect(screen.getByRole('button', { name: 'Decline Mert Demir' })).toBeVisible();

    backend.set(`GET ${listingPath}`, open({ role: 'organizer' }, { placesLeft: 2, updatedAt: '2030-01-02T12:00:00+03:00' }));
    backend.set(`GET ${listingPath}/join-requests?status=pending&status=waitlisted&status=offered&pageSize=100`, {
      status: 200, body: { page: 1, pageSize: 100, totalItems: 0, items: [] },
    });
    backend.set(`GET ${listingPath}/participants`, participants([
      { user: mert, joinRequestId: 'r1', approvedAt: '2030-01-02T12:00:00+03:00', promotedFromWaitlist: false },
    ]));
    await fireEvent.press(screen.getByRole('button', { name: 'Approve Mert Demir' }));
    expect(await screen.findByText('Mert Demir is approved.')).toBeVisible();
    expect(await screen.findByRole('header', { name: 'Participants (1 of 8)' })).toBeVisible();

    await fireEvent.press(screen.getByRole('button', { name: 'Remove Mert Demir' }));
    expect(backend.callsTo('POST', `${api}/join-requests/r1/remove`)).toHaveLength(0);
    await fireEvent.press(screen.getByRole('button', { name: 'Confirm removing Mert Demir' }));
    expect(await screen.findByText('Mert Demir was removed.')).toBeVisible();
    expect(backend.callsTo('POST', `${api}/join-requests/r1/remove`)).toHaveLength(1);
  });

  it('reloads join requests after declining even when listing updatedAt and placesLeft do not change', async () => {
    const requestsPath = `${listingPath}/join-requests?status=pending&status=waitlisted&status=offered&pageSize=100`;
    const backend = fakeApi({
      ...me200,
      [`GET ${listingPath}`]: open({ role: 'organizer' }),
      [`GET ${requestsPath}`]: {
        status: 200, body: { page: 1, pageSize: 100, totalItems: 1, items: [pending] },
      },
      [`GET ${listingPath}/participants`]: participants([]),
      [`POST ${api}/join-requests/r1/reject`]: { status: 200, body: { ...pending, status: 'rejected' } },
    });
    await renderRouter('./src/app', { initialUrl: `/activity/${listingId}` });
    expect(await screen.findByText('“Can I bring my dog?”')).toBeVisible();

    // Backend reject() ilan updatedAt ve placesLeft değerini değiştirmez; yine de liste yenilenmelidir.
    backend.set(`GET ${requestsPath}`, { status: 200, body: { page: 1, pageSize: 100, totalItems: 0, items: [] } });
    await fireEvent.press(screen.getByRole('button', { name: 'Decline Mert Demir' }));
    expect(await screen.findByText("Mert Demir's request was declined.")).toBeVisible();
    expect(await screen.findByText('No requests are waiting.')).toBeVisible();
    expect(backend.callsTo('GET', requestsPath)).toHaveLength(2);
  });
});

describe('notifications', () => {
  const notification = (id: string, readAt: string | null, listing: string | null) => ({
    id, type: 'join_request_approved', title: `Title ${id}`, body: `Body ${id}`,
    target: { listingId: listing, clubId: null, joinRequestId: null }, readAt, createdAt: '2030-01-02T10:00:00+03:00',
  });

  it('lists notifications, opens the activity and marks everything read (US-22)', async () => {
    const backend = fakeApi({
      ...me200,
      [`GET ${api}/notifications?page=1&pageSize=50`]: {
        status: 200,
        body: {
          page: 1, pageSize: 50, totalItems: 3, unreadCount: 2,
          items: [notification('n1', null, listingId), notification('n2', null, null), notification('n3', '2030-01-02T11:00:00+03:00', null)],
        },
      },
      [`POST ${api}/notifications/n1/read`]: { status: 204 },
      [`POST ${api}/notifications/read-all`]: { status: 204 },
      [`GET ${listingPath}`]: open(),
    });
    await renderRouter('./src/app', { initialUrl: '/notifications' });
    expect(await screen.findByRole('header', { name: '2 unread' })).toBeVisible();
    expect(screen.getByRole('button', { name: 'Unread: Title n1' })).toBeVisible();
    expect(screen.getByRole('button', { name: 'Title n3' })).toBeVisible();

    await fireEvent.press(screen.getByRole('button', { name: 'Mark all as read' }));
    expect(await screen.findByRole('header', { name: 'All read' })).toBeVisible();
    expect(backend.callsTo('POST', `${api}/notifications/read-all`)).toHaveLength(1);

    await fireEvent.press(screen.getByRole('button', { name: 'Title n1' }));
    expect(screen).toHavePathname(`/activity/${listingId}`);
    // Zaten okunmuştu; tek tek okundu isteği gitmez.
    expect(backend.callsTo('POST', `${api}/notifications/n1/read`)).toHaveLength(0);
  });

  it('splits notifications into tabs with unread counts', async () => {
    const counts = { messages: 1, requests: 1, activities: 0, ratings: 0, account: 0 };
    const page = (items: ReturnType<typeof notification>[]) => ({
      status: 200, body: { page: 1, pageSize: 50, totalItems: items.length, unreadCount: 2, unreadByGroup: counts, items },
    });
    const backend = fakeApi({
      ...me200,
      [`GET ${api}/notifications?page=1&pageSize=50`]: page([notification('n1', null, listingId), notification('n2', null, listingId)]),
      [`GET ${api}/notifications?group=messages&page=1&pageSize=50`]: page([notification('n2', null, listingId)]),
      [`GET ${api}/notifications?group=account&page=1&pageSize=50`]: page([]),
      [`POST ${api}/notifications/n2/read`]: { status: 204 },
    });
    await renderRouter('./src/app', { initialUrl: '/notifications' });
    await fireEvent.press(await screen.findByRole('tab', { name: 'Messages, 1 unread' }));

    expect(await screen.findByRole('header', { name: '1 unread' })).toBeVisible();
    expect(screen.queryByRole('button', { name: 'Unread: Title n1' })).toBeNull();
    backend.set(`GET ${api}/notifications?group=messages&page=1&pageSize=50`, {
      status: 200, body: { ...page([notification('n2', '2030-01-02T11:00:00+03:00', listingId)]).body, unreadCount: 1, unreadByGroup: { ...counts, messages: 0 } },
    });
    await fireEvent.press(screen.getByRole('button', { name: 'Mark all as read' }));
    expect(await screen.findByRole('header', { name: 'All read' })).toBeVisible();
    // Diğer sekmeler okunmamış kalır: toplu "read-all" çağrılmaz.
    expect(backend.callsTo('POST', `${api}/notifications/n2/read`)).toHaveLength(1);
    // Diğer sekmenin sayacı değişmez.
    expect(screen.getByRole('tab', { name: 'Requests, 1 unread' })).toBeVisible();

    await fireEvent.press(screen.getByRole('tab', { name: 'Account' }));
    expect(await screen.findByText('No account or moderation notices yet.')).toBeVisible();
  });

  it('fills the tabs itself when the server does not know them yet', async () => {
    const items = [
      { ...notification('n1', null, listingId), type: 'join_request_approved' },
      { ...notification('n2', null, listingId), type: 'new_message' },
      { ...notification('n3', null, listingId), type: 'something_new' },
    ];
    const old = { status: 200, body: { page: 1, pageSize: 50, totalItems: 3, unreadCount: 3, items } };
    fakeApi({
      ...me200,
      [`GET ${api}/notifications?page=1&pageSize=50`]: old,
      [`GET ${api}/notifications?group=messages&page=1&pageSize=50`]: old,
    });
    await renderRouter('./src/app', { initialUrl: '/notifications' });
    expect(await screen.findByRole('tab', { name: 'Account, 1 unread' })).toBeVisible();
    await fireEvent.press(screen.getByRole('tab', { name: 'Messages, 1 unread' }));
    expect(await screen.findByRole('header', { name: '1 unread' })).toBeVisible();
    expect(screen.getByRole('button', { name: 'Unread: Title n2' })).toBeVisible();
    expect(screen.queryByRole('button', { name: 'Unread: Title n1' })).toBeNull();
  });

  it('marks a single notification read when opened', async () => {
    const backend = fakeApi({
      ...me200,
      [`GET ${api}/notifications?page=1&pageSize=50`]: {
        status: 200, body: { page: 1, pageSize: 50, totalItems: 1, unreadCount: 1, items: [notification('n1', null, listingId)] },
      },
      [`POST ${api}/notifications/n1/read`]: { status: 204 },
      [`GET ${listingPath}`]: open(),
    });
    await renderRouter('./src/app', { initialUrl: '/notifications' });
    await fireEvent.press(await screen.findByRole('button', { name: 'Unread: Title n1' }));
    expect(screen).toHavePathname(`/activity/${listingId}`);
    expect(backend.callsTo('POST', `${api}/notifications/n1/read`)).toHaveLength(1);
  });
});
