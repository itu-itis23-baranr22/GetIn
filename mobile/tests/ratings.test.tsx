import { fireEvent } from '@testing-library/react-native';
import { renderRouter, screen } from 'expo-router/testing-library';
import { getItemAsync } from 'expo-secure-store';
import { fakeApi } from './fakeApi';
import { problemResponse, validationProblem } from './fixtures/problems';
import {
  attendance,
  blocksPage,
  ece,
  joinedPage,
  listing,
  listingId,
  mert,
  mertProfile,
  organizedPage,
  ratingTasks,
  session,
} from './fixtures/ratings';

const api = '/api/v1';
const listingPath = `${api}/listings/${listingId}`;
const login = { [`POST ${api}/auth/login`]: { status: 200, body: session } };

// İlk render expo-router'ı yükler; yavaş makinelerde 5 sn'lik varsayılanı aşabiliyor.
jest.setTimeout(30_000);

// Kayıtlı oturum yok; her test girişle başlar.
jest.mock('expo-secure-store', () => ({
  deleteItemAsync: jest.fn(),
  getItemAsync: jest.fn(),
  setItemAsync: jest.fn(),
}));

beforeEach(() => {
  jest.clearAllMocks();
  jest.mocked(getItemAsync).mockResolvedValue(null);
});

async function signIn() {
  await fireEvent.changeText(await screen.findByLabelText('Email'), session.user.email);
  await fireEvent.changeText(screen.getByLabelText('Password'), 'fixture-only-password');
  await fireEvent.press(await screen.findByRole('button', { name: 'Sign in' }));
}

describe('sign in', () => {
  it('asks for missing fields before calling the backend', async () => {
    const backend = fakeApi({ ...login });
    await renderRouter('./src/app', { initialUrl: '/profile' });
    await fireEvent.press(await screen.findByRole('button', { name: 'Sign in' }));
    expect(screen.getByText('Enter your email.')).toBeVisible();
    expect(screen.getByText('Enter your password.')).toBeVisible();
    expect(backend.calls).toHaveLength(0);
  });

  it('shows the backend message for wrong credentials', async () => {
    fakeApi({
      [`POST ${api}/auth/login`]: problemResponse(`${api}/auth/login`, 401, 'INVALID_CREDENTIALS', 'Sign-in failed', 'Email or password is wrong.'),
    });
    await renderRouter('./src/app', { initialUrl: '/profile' });
    await signIn();
    expect(await screen.findByText('Email or password is wrong.')).toBeVisible();
    expect(screen.getByRole('button', { name: 'Sign in' })).toBeVisible();
  });

  it('shows the profile, blocked users and signs out', async () => {
    const backend = fakeApi({
      ...login,
      [`GET ${api}/users/me/blocks?page=1&pageSize=50`]: { status: 200, body: blocksPage },
      [`DELETE ${api}/users/${mert.id}/block`]: { status: 204 },
      [`POST ${api}/auth/logout`]: { status: 204 },
    });
    await renderRouter('./src/app', { initialUrl: '/profile' });
    await signIn();

    expect(await screen.findByText(session.user.email)).toBeVisible();
    expect(screen.getByLabelText('Trust New member')).toBeVisible();
    expect(await screen.findByText('Mert Demir')).toBeVisible();
    expect(screen.getByText('Often cancels')).toBeVisible();
    expect(backend.calls.at(-1)?.authorization).toBe('Bearer fixture-token');

    await fireEvent.press(screen.getByRole('button', { name: 'Unblock Mert Demir' }));
    expect(await screen.findByText('You have not blocked anyone.')).toBeVisible();
    expect(backend.callsTo('DELETE', `${api}/users/${mert.id}/block`)).toHaveLength(1);

    await fireEvent.press(screen.getByRole('button', { name: 'Sign out' }));
    expect(screen.getByRole('button', { name: 'Sign in' })).toBeVisible();
    expect(backend.callsTo('POST', `${api}/auth/logout`)[0]?.authorization).toBe('Bearer fixture-token');
  });

  it('signs out when the backend rejects the session', async () => {
    fakeApi({
      ...login,
      [`GET ${api}/users/me/blocks?page=1&pageSize=50`]: problemResponse(`${api}/users/me/blocks`, 401, 'UNAUTHENTICATED', 'Sign-in required', 'Sign in to continue.'),
    });
    await renderRouter('./src/app', { initialUrl: '/profile' });
    await signIn();
    expect(await screen.findByRole('button', { name: 'Sign in' })).toBeVisible();
  });
});

describe('my activities', () => {
  it('lists upcoming and finished activities and opens one', async () => {
    fakeApi({
      ...login,
      [`GET ${api}/users/me/blocks?page=1&pageSize=50`]: { status: 200, body: { ...blocksPage, totalItems: 0, items: [] } },
      [`GET ${api}/listings?organizer=me&pageSize=50`]: { status: 200, body: organizedPage },
      [`GET ${api}/users/me/join-requests?status=pending&status=approved&status=waitlisted&status=offered&upcomingOnly=true&pageSize=100`]: {
        status: 200,
        body: { ...joinedPage, totalItems: 1, items: [joinedPage.items[1]!] },
      },
      [`GET ${api}/users/me/join-requests?status=approved&upcomingOnly=false&pageSize=100`]: { status: 200, body: joinedPage },
      [`GET ${listingPath}`]: { status: 200, body: listing('participant') },
      [`GET ${listingPath}/ratings/mine`]: { status: 200, body: ratingTasks },
    });
    await renderRouter('./src/app', { initialUrl: '/profile' });
    await signIn();
    await fireEvent.press(screen.getByRole('tab', { name: 'My Activities' }));

    const links = await screen.findAllByRole('link');
    expect(links.map((link) => link.props.accessibilityLabel)).toEqual([
      'Upcoming climbing, Going',
      'Belgrad Ormanı sabah yürüyüşü, You joined',
      'Moda sahil koşusu, You organized',
    ]);

    await fireEvent.press(links[1]!);
    expect(screen).toHavePathname(`/activity/${listingId}`);
    expect(await screen.findByRole('header', { name: 'Ratings' })).toBeVisible();
  });
});

describe('after an activity', () => {
  async function openActivity() {
    await renderRouter('./src/app', { initialUrl: `/activity/${listingId}` });
    await signIn();
  }

  it('lets an attendee rate the others once with 1 to 5 stars (US-24)', async () => {
    const backend = fakeApi({
      ...login,
      [`GET ${listingPath}`]: { status: 200, body: listing('participant') },
      [`GET ${listingPath}/ratings/mine`]: { status: 200, body: ratingTasks },
      [`POST ${listingPath}/ratings`]: (body) => ({
        status: 201,
        body: { id: 'r1', rateeId: (body as { rateeId: string }).rateeId, stars: 4, createdAt: '2030-01-06T10:00:00+03:00' },
      }),
    });
    await openActivity();

    expect(await screen.findByRole('button', { name: 'Rate Ece Kaya' })).toBeVisible();
    expect(screen.getAllByLabelText('Trust 4.3 / 5').length).toBeGreaterThan(0);
    expect(screen.getByText('✓ Rated')).toBeVisible();
    const rate = screen.getByRole('button', { name: 'Rate Ece Kaya' });
    expect(rate).toBeDisabled();

    await fireEvent.press(screen.getByRole('radio', { name: '4 stars for Ece Kaya' }));
    expect(screen.getByRole('radio', { name: '4 stars for Ece Kaya' })).toBeChecked();
    await fireEvent.press(rate);

    expect(backend.callsTo('POST', `${listingPath}/ratings`).map((call) => call.body)).toEqual([{ rateeId: ece.id, stars: 4 }]);
    expect(await screen.findAllByText('✓ Rated')).toHaveLength(2);
    expect(screen.queryByRole('button', { name: 'Rate Ece Kaya' })).toBeNull();
  });

  it('explains when rating has not opened yet and offers a dispute', async () => {
    fakeApi({
      ...login,
      [`GET ${listingPath}`]: { status: 200, body: listing('participant') },
      [`GET ${listingPath}/ratings/mine`]: { status: 200, body: { ...ratingTasks, windowOpen: false } },
    });
    await openActivity();
    expect(await screen.findByText(/Rating opens when attendance is final/)).toBeVisible();
    expect(screen.getByRole('button', { name: 'Marked as a no-show by mistake?' })).toBeVisible();
  });

  it('keeps rating open when windowOpen is true even if the device clock is ahead of windowClosesAt', async () => {
    fakeApi({
      ...login,
      [`GET ${listingPath}`]: { status: 200, body: listing('participant') },
      [`GET ${listingPath}/ratings/mine`]: {
        status: 200,
        body: { ...ratingTasks, windowOpen: true, windowClosesAt: '2020-01-01T00:00:00+03:00' },
      },
    });
    await openActivity();
    expect(await screen.findByRole('button', { name: 'Rate Ece Kaya' })).toBeVisible();
  });

  it('lets the organizer mark a no-show and save attendance (US-39)', async () => {
    const backend = fakeApi({
      ...login,
      [`GET ${listingPath}`]: { status: 200, body: listing('organizer') },
      [`GET ${listingPath}/attendance`]: { status: 200, body: attendance },
      [`GET ${listingPath}/join-requests?status=pending&status=waitlisted&status=offered&pageSize=100`]: {
        status: 200, body: { page: 1, pageSize: 100, totalItems: 0, items: [] },
      },
      [`GET ${listingPath}/participants`]: {
        status: 200,
        body: { organizer: ece, items: [{ user: mert, joinRequestId: 'j9', approvedAt: '2030-01-02T10:00:00+03:00', promotedFromWaitlist: false }] },
      },
      [`PUT ${listingPath}/attendance`]: {
        status: 200,
        body: { ...attendance, entries: [{ user: ece, status: 'unmarked' }, { user: mert, status: 'no_show' }] },
      },
      [`GET ${listingPath}/ratings/mine`]: { status: 200, body: { ...ratingTasks, windowOpen: false } },
    });
    await openActivity();

    const save = await screen.findByRole('button', { name: 'Save attendance' });
    expect(save).toBeDisabled();
    await fireEvent.press(screen.getByRole('button', { name: 'Mert Demir: no-show' }));
    expect(screen.getByRole('button', { name: 'Mert Demir: no-show', selected: true })).toBeVisible();
    await fireEvent.press(save);

    expect(await screen.findByText('Attendance saved.')).toBeVisible();
    expect(backend.callsTo('PUT', `${listingPath}/attendance`)[0]?.body).toEqual({
      entries: [{ userId: mert.id, status: 'no_show' }],
    });
    // Organizatöre itiraz formu gösterilmez.
    expect(screen.queryByRole('button', { name: 'Marked as a no-show by mistake?' })).toBeNull();
  });

  it('lets a no-show dispute the marking (US-45)', async () => {
    const backend = fakeApi({
      ...login,
      [`GET ${listingPath}`]: { status: 200, body: listing('participant') },
      [`GET ${listingPath}/ratings/mine`]: problemResponse(`${listingPath}/ratings/mine`, 403, 'NOT_AN_ATTENDEE', 'Forbidden', 'You did not attend this activity.'),
      [`POST ${listingPath}/no-show-dispute`]: {
        status: 201,
        body: { id: 'd1', listingId, status: 'pending', createdAt: '2030-01-05T10:00:00+03:00' },
      },
    });
    await openActivity();

    expect(await screen.findByText(/The organizer marked you as a no-show/)).toBeVisible();
    const field = screen.getByLabelText('Dispute the no-show marking');
    await fireEvent.changeText(field, 'too short');
    await fireEvent.press(screen.getByRole('button', { name: 'Send dispute' }));
    expect(screen.getByText('Write between 10 and 500 characters.')).toBeVisible();
    expect(backend.callsTo('POST', `${listingPath}/no-show-dispute`)).toHaveLength(0);

    await fireEvent.changeText(field, '  I was there, ask Ece.  ');
    await fireEvent.press(screen.getByRole('button', { name: 'Send dispute' }));
    expect(await screen.findByText(/Your dispute was sent to the moderators/)).toBeVisible();
    expect(backend.callsTo('POST', `${listingPath}/no-show-dispute`)[0]?.body).toEqual({ explanation: 'I was there, ask Ece.' });
  });

  it('shows the backend field error for a dispute', async () => {
    fakeApi({
      ...login,
      [`GET ${listingPath}`]: { status: 200, body: listing('participant') },
      [`GET ${listingPath}/ratings/mine`]: problemResponse(`${listingPath}/ratings/mine`, 403, 'NOT_AN_ATTENDEE', 'Forbidden', 'You did not attend this activity.'),
      [`POST ${listingPath}/no-show-dispute`]: validationProblem(`${listingPath}/no-show-dispute`, {
        field: 'body.explanation', code: 'string_too_short', message: 'Write at least 10 characters.',
      }),
    });
    await openActivity();
    await fireEvent.changeText(await screen.findByLabelText('Dispute the no-show marking'), 'abcdefghij');
    await fireEvent.press(screen.getByRole('button', { name: 'Send dispute' }));
    expect(await screen.findByText('Write at least 10 characters.')).toBeVisible();
  });

  it('shows nothing to rate for people who were not in the activity', async () => {
    fakeApi({
      ...login,
      [`GET ${listingPath}`]: { status: 200, body: listing('none') },
    });
    await openActivity();
    expect(await screen.findByRole('header', { name: 'Organizer' })).toBeVisible();
    expect(screen.queryByRole('header', { name: 'Ratings' })).toBeNull();
  });
});

describe('public profile', () => {
  it('shows the trust score, the often-cancels warning and blocks after confirming (US-25, US-40, US-42)', async () => {
    const backend = fakeApi({
      ...login,
      [`GET ${api}/users/${mert.id}`]: { status: 200, body: mertProfile },
      [`PUT ${api}/users/${mert.id}/block`]: { status: 204 },
      [`DELETE ${api}/users/${mert.id}/block`]: { status: 204 },
    });
    await renderRouter('./src/app', { initialUrl: `/users/${mert.id}` });
    await signIn();

    expect(await screen.findByRole('header', { name: 'Mert Demir' })).toBeVisible();
    expect(screen.getByLabelText('Trust 2.5 / 5')).toBeVisible();
    expect(screen.getByLabelText('Warning: often cancels or does not show up')).toBeVisible();
    expect(screen.getByText('Based on 4 ratings from past activities.')).toBeVisible();

    await fireEvent.press(screen.getByRole('button', { name: 'Block Mert Demir' }));
    expect(backend.callsTo('PUT', `${api}/users/${mert.id}/block`)).toHaveLength(0);
    await fireEvent.press(screen.getByRole('button', { name: 'Yes, block' }));
    expect(await screen.findByText('You blocked Mert Demir.')).toBeVisible();
    expect(backend.callsTo('PUT', `${api}/users/${mert.id}/block`)).toHaveLength(1);

    await fireEvent.press(screen.getByRole('button', { name: 'Unblock Mert Demir' }));
    expect(await screen.findByRole('button', { name: 'Block Mert Demir' })).toBeVisible();
  });

  it('does not offer to block yourself', async () => {
    fakeApi({
      ...login,
      [`GET ${api}/users/${session.user.id}`]: { status: 200, body: { ...mertProfile, ...session.user, isBlockedByMe: false } },
    });
    await renderRouter('./src/app', { initialUrl: `/users/${session.user.id}` });
    await signIn();
    expect(await screen.findByRole('header', { name: session.user.displayName })).toBeVisible();
    expect(screen.queryByRole('button', { name: /^Block/ })).toBeNull();
  });
});
