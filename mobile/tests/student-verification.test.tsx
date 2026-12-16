import { fireEvent } from '@testing-library/react-native';
import { renderRouter, screen } from 'expo-router/testing-library';
import { getItemAsync } from 'expo-secure-store';
import { fakeApi } from './fakeApi';
import { problemResponse } from './fixtures/problems';
import { session } from './fixtures/ratings';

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
const request = `${api}/users/me/student-verification`;
const confirm = `${api}/student-verification/confirm`;
const badge = { universityId: 'u-itu', universityName: 'İstanbul Teknik Üniversitesi' };
const pending = { email: 'ali@itu.edu.tr', expiresAt: '2030-01-09T12:00:00+03:00' };
const me = (extra = {}) => ({ status: 200, body: { ...session.user, ...extra } });
const profileRoutes = {
  [`GET ${api}/users/me`]: me(),
  [`GET ${api}/users/me/blocks?page=1&pageSize=50`]: {
    status: 200, body: { items: [], totalItems: 0, page: 1, pageSize: 50 },
  },
};

async function openProfile() {
  await renderRouter('./src/app', { initialUrl: '/profile' });
  expect(await screen.findByRole('header', { name: 'Student verification' })).toBeVisible();
}

describe('request (US-07)', () => {
  it('sends a link to the university email and shows the badge once the link was opened', async () => {
    const backend = fakeApi({ ...profileRoutes, [`POST ${request}`]: { status: 202, headers: { 'Content-Type': 'application/json' }, body: pending } });
    await openProfile();

    await fireEvent.changeText(screen.getByLabelText('University email'), 'not-an-email');
    await fireEvent.press(screen.getByRole('button', { name: 'Send verification link' }));
    expect(screen.getByText('Enter your university email address.')).toBeVisible();
    expect(backend.callsTo('POST', request)).toHaveLength(0);

    await fireEvent.changeText(screen.getByLabelText('University email'), ' ali@itu.edu.tr ');
    await fireEvent.press(screen.getByRole('button', { name: 'Send verification link' }));
    expect(await screen.findByText(
      'We sent a link to ali@itu.edu.tr. It is valid for 24 hours. Open it on any device to finish verifying.',
    )).toBeVisible();
    expect(backend.callsTo('POST', request)[0]?.body).toEqual({ email: 'ali@itu.edu.tr' });
    expect(screen.getByRole('button', { name: 'Send a new link' })).toBeVisible();

    backend.set(`GET ${api}/users/me`, me({ verifiedStudent: badge }));
    await fireEvent.press(screen.getByRole('button', { name: 'I opened the link' }));
    expect(await screen.findByText('✓ You are a verified student of İstanbul Teknik Üniversitesi.')).toBeVisible();
    expect(screen.queryByLabelText('University email')).toBeNull();
  });

  it('shows the pending link from the profile and the server’s reason for a refused address', async () => {
    fakeApi({
      ...profileRoutes,
      [`GET ${api}/users/me`]: me({ pendingStudentVerification: pending }),
      [`POST ${request}`]: problemResponse(request, 422, 'UNRECOGNISED_DOMAIN', 'University not recognised',
        'This address does not belong to a recognised university.'),
    });
    await openProfile();
    expect(screen.getByText(/^A link was sent to ali@itu\.edu\.tr\. It is valid until /)).toBeVisible();
    expect(screen.getByLabelText('University email')).toHaveDisplayValue('ali@itu.edu.tr');

    await fireEvent.changeText(screen.getByLabelText('University email'), 'ali@gmail.com');
    await fireEvent.press(screen.getByRole('button', { name: 'Send a new link' }));
    expect(await screen.findByText('This address does not belong to a recognised university.')).toBeVisible();
  });
});

describe('link (getin://verify-student?token=…)', () => {
  it('confirms the link and refreshes the signed-in profile', async () => {
    const backend = fakeApi({
      ...profileRoutes,
      [`POST ${confirm}`]: { status: 200, body: { verifiedStudent: badge, verifiedAt: '2030-01-08T12:00:00+03:00' } },
    });
    await renderRouter('./src/app', { initialUrl: '/verify-student?token=link-token' });
    backend.set(`GET ${api}/users/me`, me({ verifiedStudent: badge }));
    expect(await screen.findByText('✓ You are now a verified student of İstanbul Teknik Üniversitesi.')).toBeVisible();
    expect(backend.callsTo('POST', confirm).map((call) => call.body)).toEqual([{ token: 'link-token' }]);
  });

  it('works without signing in and explains an expired link', async () => {
    jest.mocked(getItemAsync).mockResolvedValue(null);
    const backend = fakeApi({
      [`POST ${confirm}`]: problemResponse(confirm, 400, 'VERIFICATION_TOKEN_INVALID', 'Invalid link',
        'This link has expired or was already used. Request a new one.'),
    });
    await renderRouter('./src/app', { initialUrl: '/verify-student?token=old-token' });
    expect(await screen.findByText(
      'This link has expired, was already used, or a newer link was sent. Request a new one.',
    )).toBeVisible();
    expect(screen.getByText('Sign in on the Profile tab to request a new link.')).toBeVisible();
    expect(backend.callsTo('POST', confirm)[0]?.authorization).toBeNull();
  });
});
