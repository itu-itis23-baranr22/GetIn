import { fireEvent } from '@testing-library/react-native';
import { renderRouter, screen, waitFor } from 'expo-router/testing-library';
import { deleteItemAsync, getItemAsync } from 'expo-secure-store';
import { fakeApi } from './fakeApi';
import { problemResponse, validationProblem } from './fixtures/problems';
import { session } from './fixtures/ratings';

// US-06 (#25): hesap silme. Web karşılığı web/src/components/DeleteAccount.test.tsx.
jest.setTimeout(30_000);
jest.mock('expo-secure-store', () => ({
  deleteItemAsync: jest.fn(),
  getItemAsync: jest.fn(),
  setItemAsync: jest.fn(),
}));

const api = '/api/v1';
const tokenKey = 'getin.accessToken';
const me = `${api}/users/me`;
const signedIn = {
  [`GET ${me}`]: { status: 200, body: session.user },
  [`GET ${api}/users/me/blocks?page=1&pageSize=50`]: {
    status: 200, body: { items: [], totalItems: 0, page: 1, pageSize: 50 },
  },
};

beforeEach(() => {
  jest.resetAllMocks();
  jest.mocked(getItemAsync).mockResolvedValue(session.accessToken);
});

async function openPanel() {
  await renderRouter('./src/app', { initialUrl: '/profile' });
  await fireEvent.press(await screen.findByRole('button', { name: 'Delete account' }));
}

const passwordField = () => screen.getByLabelText('Enter your password to confirm');
const confirm = () => fireEvent.press(screen.getByRole('button', { name: 'Delete my account' }));

it('explains the consequences first and sends nothing when the user keeps the account', async () => {
  const backend = fakeApi({ ...signedIn });
  await openPanel();

  expect(screen.getByText('This is permanent and cannot be undone.')).toBeVisible();
  expect(screen.getByText(/Your upcoming listings are cancelled/)).toBeVisible();
  expect(screen.getByText(/shown as written by “Deleted user”/)).toBeVisible();
  await fireEvent.changeText(passwordField(), 'secret');
  await fireEvent.press(screen.getByRole('button', { name: 'Keep my account' }));

  expect(screen.queryByText('This is permanent and cannot be undone.')).toBeNull();
  expect(backend.calls.filter((call) => call.method === 'DELETE')).toHaveLength(0);
  // Yeniden açılınca yazılan şifre durmaz.
  await fireEvent.press(screen.getByRole('button', { name: 'Delete account' }));
  expect(passwordField().props.value).toBe('');
});

it('does not send a request without a password', async () => {
  const backend = fakeApi({ ...signedIn });
  await openPanel();

  await confirm();

  expect(screen.getByText('Enter your password.')).toBeVisible();
  expect(backend.calls.filter((call) => call.method === 'DELETE')).toHaveLength(0);
});

it('US-06-S1: deletes the account with the password, signs out and says so', async () => {
  const backend = fakeApi({ ...signedIn, [`DELETE ${me}`]: { status: 204 } });
  await openPanel();

  await fireEvent.changeText(passwordField(), 'correct horse');
  await confirm();

  expect(await screen.findByText('Your account has been deleted.')).toBeVisible();
  expect(screen.getByRole('button', { name: 'Sign in' })).toBeVisible();
  expect(deleteItemAsync).toHaveBeenCalledWith(tokenKey);
  const deletions = backend.callsTo('DELETE', me);
  expect(deletions).toHaveLength(1);
  expect(deletions[0]?.body).toEqual({ password: 'correct horse' });
  expect(deletions[0]?.authorization).toBe(`Bearer ${session.accessToken}`);
  // Sunucu push token'larını hesapla siler; ayrıca çıkış ya da push isteği atılmaz.
  expect(backend.calls.filter((call) => call.method !== 'GET' && call.method !== 'DELETE')).toHaveLength(0);
  expect(backend.calls.filter((call) => call.method === 'DELETE')).toHaveLength(1);

  // Başka bir hesapla giriş yapılınca bildirim kalkar.
  backend.set(`POST ${api}/auth/login`, { status: 200, body: session });
  await fireEvent.changeText(screen.getByLabelText('Email'), session.user.email);
  await fireEvent.changeText(screen.getByLabelText('Password'), 'another-password');
  await fireEvent.press(screen.getByRole('button', { name: 'Sign in' }));
  expect(await screen.findByText(session.user.email)).toBeVisible();
  expect(screen.queryByText('Your account has been deleted.')).toBeNull();
});

it('shows a wrong password next to the field and keeps the session', async () => {
  fakeApi({
    ...signedIn,
    [`DELETE ${me}`]: validationProblem(me, { field: 'password', code: 'wrong_password', message: 'The password is wrong' }),
  });
  await openPanel();

  await fireEvent.changeText(passwordField(), 'wrong');
  await confirm();

  expect(await screen.findByText('The password is wrong')).toBeVisible();
  expect(screen.getByRole('button', { name: 'Delete my account' })).toBeEnabled();
  expect(screen.getByText(session.user.email)).toBeVisible();
  expect(deleteItemAsync).not.toHaveBeenCalled();
});

it('does not claim the account was deleted after a server error', async () => {
  fakeApi({
    ...signedIn,
    [`DELETE ${me}`]: problemResponse(me, 500, 'INTERNAL_ERROR', 'Internal error', 'Try again later.'),
  });
  await openPanel();

  await fireEvent.changeText(passwordField(), 'secret');
  await confirm();

  expect(await screen.findByText('Try again later.')).toBeVisible();
  expect(screen.queryByText('Your account has been deleted.')).toBeNull();
  expect(screen.getByText(session.user.email)).toBeVisible();
  expect(deleteItemAsync).not.toHaveBeenCalled();
});

it('sends the user to sign in when the session expired meanwhile', async () => {
  fakeApi({
    ...signedIn,
    [`DELETE ${me}`]: problemResponse(me, 401, 'UNAUTHENTICATED', 'Sign-in required', 'Sign in to continue.'),
  });
  await openPanel();

  await fireEvent.changeText(passwordField(), 'secret');
  await confirm();

  expect(await screen.findByRole('button', { name: 'Sign in' })).toBeVisible();
  expect(screen.queryByText('Your account has been deleted.')).toBeNull();
  await waitFor(() => expect(deleteItemAsync).toHaveBeenCalledWith(tokenKey));
});
