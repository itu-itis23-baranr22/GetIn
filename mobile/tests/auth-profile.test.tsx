import { fireEvent } from '@testing-library/react-native';
import { renderRouter, screen } from 'expo-router/testing-library';
import { deleteItemAsync, getItemAsync, setItemAsync } from 'expo-secure-store';
import { fakeApi } from './fakeApi';
import { problemResponse } from './fixtures/problems';
import { authResponses } from './fixtures/auth';

// İlk render yavaş makinede 5 sn'yi aşabiliyor.
jest.setTimeout(30_000);
jest.mock('expo-secure-store', () => ({
  deleteItemAsync: jest.fn(),
  getItemAsync: jest.fn(),
  setItemAsync: jest.fn(),
}));

const api = '/api/v1';
const tokenKey = 'getin.accessToken';
const session = authResponses.login.success.body;
// Profil sekmesi girişten sonra engellediğim kullanıcıları da yükler (#47).
const noBlocks = {
  [`GET ${api}/users/me/blocks?page=1&pageSize=50`]: {
    status: 200,
    body: { items: [], totalItems: 0, page: 1, pageSize: 50 },
  },
};

beforeEach(() => {
  jest.resetAllMocks();
  jest.mocked(getItemAsync).mockResolvedValue(null);
});

it('signs in using the API and saves the returned token', async () => {
  const backend = fakeApi({ ...noBlocks, [`POST ${api}/auth/login`]: authResponses.login.success });
  await renderRouter('./src/app', { initialUrl: '/profile' });
  await fireEvent.changeText(await screen.findByLabelText('Email'), session.user.email);
  await fireEvent.changeText(screen.getByLabelText('Password'), 'fixture-only-password');
  await fireEvent.press(screen.getByRole('button', { name: 'Sign in' }));
  expect(await screen.findByText(session.user.email)).toBeVisible();
  expect(backend.callsTo('POST', `${api}/auth/login`)[0]?.body).toEqual({
    email: session.user.email,
    password: 'fixture-only-password',
  });
  expect(setItemAsync).toHaveBeenCalledWith(tokenKey, session.accessToken);
});

it('requires both confirmations before registering and stores only the access token', async () => {
  const backend = fakeApi({
    ...noBlocks,
    [`POST ${api}/auth/register`]: { status: 201, body: session },
  });
  await renderRouter('./src/app', { initialUrl: '/profile' });
  await fireEvent.press(await screen.findByRole('button', { name: 'Create an account' }));
  await fireEvent.changeText(screen.getByLabelText('Name', { exact: true }), session.user.displayName);
  await fireEvent.changeText(screen.getByLabelText('Email', { exact: true }), session.user.email);
  await fireEvent.changeText(screen.getByLabelText('Password'), 'fixture-password');
  await fireEvent.press(screen.getByRole('button', { name: 'Create account' }));
  expect(backend.calls).toHaveLength(0);
  expect(screen.getByText('Read and accept the privacy notice.')).toBeVisible();
  await fireEvent.press(screen.getByRole('checkbox', { name: /at least 18/ }));
  await fireEvent.press(screen.getByRole('checkbox', { name: /read and accept/ }));
  await fireEvent.press(screen.getByRole('button', { name: 'Create account' }));
  expect(await screen.findByText(session.user.email)).toBeVisible();
  expect(backend.callsTo('POST', `${api}/auth/register`)[0]?.body).toMatchObject({
    isAdult: true,
    privacyNoticeAccepted: true,
  });
  expect(setItemAsync).toHaveBeenCalledWith(tokenKey, session.accessToken);
});

it('restores the session before loading the profile, updates interests and clears the token on sign-out', async () => {
  const category = { id: 'hiking', name: 'Hiking', description: '' };
  jest.mocked(getItemAsync).mockResolvedValue(session.accessToken);
  const backend = fakeApi({
    ...noBlocks,
    [`GET ${api}/users/me`]: { status: 200, body: session.user },
    [`GET ${api}/categories`]: { status: 200, body: { items: [category] } },
    [`PATCH ${api}/users/me`]: {
      status: 200,
      body: { ...session.user, displayName: 'Ece Updated', interests: [
        { categoryId: category.id, categoryName: category.name, experienceLevel: 'advanced' },
      ] },
    },
    [`POST ${api}/auth/logout`]: { status: 204 },
  });
  await renderRouter('./src/app', { initialUrl: '/profile' });
  await fireEvent.press(await screen.findByRole('button', { name: 'Edit profile' }));
  await fireEvent.changeText(screen.getByLabelText('Display name'), 'Ece Updated');
  await fireEvent.press(await screen.findByRole('button', { name: 'Hiking: advanced' }));
  await fireEvent.press(screen.getByRole('button', { name: 'Save profile' }));
  expect(await screen.findByText('Ece Updated')).toBeVisible();
  expect(backend.callsTo('GET', `${api}/users/me`)[0]?.authorization).toBe(`Bearer ${session.accessToken}`);
  expect(backend.callsTo('PATCH', `${api}/users/me`)[0]?.body).toEqual({
    displayName: 'Ece Updated',
    interests: [{ categoryId: category.id, experienceLevel: 'advanced' }],
  });
  await fireEvent.press(screen.getByRole('button', { name: 'Sign out' }));
  expect(await screen.findByRole('button', { name: 'Sign in' })).toBeVisible();
  expect(deleteItemAsync).toHaveBeenCalledWith(tokenKey);
});

it('removes a stored token rejected by the backend', async () => {
  jest.mocked(getItemAsync).mockResolvedValue(session.accessToken);
  fakeApi({
    [`GET ${api}/users/me`]: problemResponse(`${api}/users/me`, 401, 'UNAUTHENTICATED', 'Sign-in required', 'Sign in to continue.'),
  });
  await renderRouter('./src/app', { initialUrl: '/profile' });
  expect(await screen.findByRole('button', { name: 'Sign in' })).toBeVisible();
  expect(deleteItemAsync).toHaveBeenCalledWith(tokenKey);
});
