import { fireEvent } from '@testing-library/react-native';
import { renderRouter, screen } from 'expo-router/testing-library';
import { getItemAsync } from 'expo-secure-store';
import { fakeApi } from './fakeApi';
import { problemResponse } from './fixtures/problems';

// US-32: mobile asks for the reset link; the link itself opens on web.
jest.setTimeout(30_000);
jest.mock('expo-secure-store', () => ({
  deleteItemAsync: jest.fn(),
  getItemAsync: jest.fn(),
  setItemAsync: jest.fn(),
}));

const api = '/api/v1';
const resetPath = `${api}/auth/password-reset/request`;

beforeEach(() => {
  jest.resetAllMocks();
  jest.mocked(getItemAsync).mockResolvedValue(null);
});

it('requests a password reset link from the sign-in form (US-32)', async () => {
  const backend = fakeApi({ [`POST ${resetPath}`]: { status: 202 } });
  await renderRouter('./src/app', { initialUrl: '/profile' });
  await fireEvent.press(await screen.findByRole('button', { name: 'Forgot password?' }));
  expect(screen.getByText('Reset your password')).toBeVisible();

  await fireEvent.press(screen.getByRole('button', { name: 'Send reset link' }));
  expect(screen.getByText('Enter your email.')).toBeVisible();
  expect(backend.callsTo('POST', resetPath)).toHaveLength(0);

  await fireEvent.changeText(screen.getByLabelText('Email'), ' ayse@example.com ');
  await fireEvent.press(screen.getByRole('button', { name: 'Send reset link' }));
  expect(await screen.findByText(/If an account exists for this email/)).toBeVisible();
  expect(backend.callsTo('POST', resetPath)[0]?.body).toEqual({ email: 'ayse@example.com' });

  await fireEvent.press(screen.getByRole('button', { name: 'Back to sign in' }));
  expect(await screen.findByRole('button', { name: 'Sign in' })).toBeVisible();
});

it('shows the server error when the reset request fails', async () => {
  fakeApi({
    [`POST ${resetPath}`]: problemResponse(resetPath, 429, 'RATE_LIMITED', 'Too many requests', 'Try again in a minute.'),
  });
  await renderRouter('./src/app', { initialUrl: '/profile' });
  await fireEvent.press(await screen.findByRole('button', { name: 'Forgot password?' }));
  await fireEvent.changeText(screen.getByLabelText('Email'), 'ayse@example.com');
  await fireEvent.press(screen.getByRole('button', { name: 'Send reset link' }));
  expect(await screen.findByText('Try again in a minute.')).toBeVisible();
});
