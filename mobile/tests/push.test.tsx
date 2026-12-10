import { act, fireEvent } from '@testing-library/react-native';
import Constants from 'expo-constants';
import * as Device from 'expo-device';
import * as Notifications from 'expo-notifications';
import {
  getPermissionsAsync,
  requestPermissionsAsync,
  type NotificationResponse,
} from 'expo-notifications';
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

const device = Device as { isDevice: boolean };
const config = Constants.expoConfig as { extra?: Record<string, unknown> };
const token = 'ExponentPushToken[test-device]';

beforeEach(() => {
  jest.clearAllMocks();
  jest.mocked(getItemAsync).mockResolvedValue(session.accessToken);
  device.isDevice = false;
  // clearAllMocks önceki testin mockResolvedValue'sunu silmez.
  const granted = { granted: true, canAskAgain: true, status: 'granted' } as Awaited<ReturnType<typeof getPermissionsAsync>>;
  jest.mocked(getPermissionsAsync).mockResolvedValue(granted);
  jest.mocked(requestPermissionsAsync).mockResolvedValue(granted);
  config.extra = { ...config.extra, eas: { projectId: 'test-project' } };
});

const api = '/api/v1';
const preferencesPath = `${api}/users/me/notification-preferences`;
const tokensPath = `${api}/users/me/push-tokens`;
const preferences = (overrides: Record<string, boolean> = {}) => ({
  status: 200,
  body: {
    push: [
      { type: 'join_request_approved', enabled: true },
      { type: 'new_message', enabled: true },
      { type: 'some_future_type', enabled: true },
    ].map((item) => ({ ...item, enabled: overrides[item.type] ?? item.enabled })),
  },
});
const base = {
  [`GET ${api}/users/me`]: { status: 200, body: session.user },
  [`GET ${preferencesPath}`]: preferences(),
};

async function openSettings() {
  await renderRouter('./src/app', { initialUrl: '/notification-settings' });
  expect(await screen.findByRole('switch', { name: 'New message on an activity board' })).toBeVisible();
}

describe('preferences (US-38)', () => {
  it('turns one event type off and keeps the others', async () => {
    const backend = fakeApi({
      ...base,
      [`PUT ${preferencesPath}`]: preferences({ new_message: false }),
    });
    await openSettings();
    expect(screen.getByRole('switch', { name: 'some future type' })).toBeVisible();
    expect(screen.getByText('Turned-off types still appear in the Notifications tab.')).toBeVisible();

    await fireEvent(screen.getByRole('switch', { name: 'New message on an activity board' }), 'valueChange', false);
    expect(backend.callsTo('PUT', preferencesPath)[0]?.body).toEqual({
      push: [
        { type: 'join_request_approved', enabled: true },
        { type: 'new_message', enabled: false },
        { type: 'some_future_type', enabled: true },
      ],
    });
    expect(screen.getByRole('switch', { name: 'New message on an activity board' })).toHaveProp('value', false);
  });

  it('restores the switch when saving fails', async () => {
    fakeApi({
      ...base,
      [`PUT ${preferencesPath}`]: problemResponse(preferencesPath, 503, 'SERVICE_UNAVAILABLE', 'Unavailable', 'Try again later.'),
    });
    await openSettings();
    await fireEvent(screen.getByRole('switch', { name: 'My request is approved' }), 'valueChange', false);
    expect(await screen.findByText('Try again later.')).toBeVisible();
    expect(screen.getByRole('switch', { name: 'My request is approved' })).toHaveProp('value', true);
  });

  it('opens the settings from the Notifications tab', async () => {
    fakeApi({
      ...base,
      [`GET ${api}/notifications?page=1&pageSize=50`]: { status: 200, body: { page: 1, pageSize: 50, totalItems: 0, unreadCount: 0, items: [] } },
    });
    await renderRouter('./src/app', { initialUrl: '/notifications' });
    await fireEvent.press(await screen.findByRole('button', { name: 'Notification settings' }));
    expect(await screen.findByRole('switch', { name: 'My request is approved' })).toBeVisible();
  });
});

describe('device registration', () => {
  it('explains that push needs the installed app on a phone', async () => {
    const backend = fakeApi({ ...base });
    await openSettings();
    await fireEvent.press(screen.getByRole('button', { name: 'Turn on push for this device' }));
    expect(await screen.findByText('Push works in the installed app on a phone, not in Expo Go or a simulator.')).toBeVisible();
    expect(backend.callsTo('POST', tokensPath)).toHaveLength(0);
  });

  it('asks for permission and says when it is refused', async () => {
    device.isDevice = true;
    const refused = { granted: false, canAskAgain: true, status: 'denied' } as Awaited<ReturnType<typeof getPermissionsAsync>>;
    jest.mocked(getPermissionsAsync).mockResolvedValue(refused);
    jest.mocked(requestPermissionsAsync).mockResolvedValue(refused);
    const backend = fakeApi({ ...base });
    await openSettings();
    await fireEvent.press(screen.getByRole('button', { name: 'Turn on push for this device' }));
    expect(await screen.findByText('Notifications are turned off for GetIn in your phone’s settings.')).toBeVisible();
    expect(requestPermissionsAsync).toHaveBeenCalled();
    expect(backend.callsTo('POST', tokensPath)).toHaveLength(0);
  });

  it('registers the device when signed in and removes it on sign-out', async () => {
    device.isDevice = true;
    const backend = fakeApi({
      ...base,
      [`POST ${tokensPath}`]: { status: 204 },
      [`DELETE ${tokensPath}/${encodeURIComponent(token)}`]: { status: 204 },
      [`POST ${api}/auth/logout`]: { status: 204 },
      [`GET ${api}/users/me/blocks?page=1&pageSize=50`]: { status: 200, body: { items: [], totalItems: 0, page: 1, pageSize: 50 } },
    });
    await renderRouter('./src/app', { initialUrl: '/profile' });
    await fireEvent.press(await screen.findByRole('button', { name: 'Sign out' }));

    expect(backend.callsTo('POST', tokensPath).map((call) => call.body)).toEqual([{ token, platform: 'ios' }]);
    const removed = backend.callsTo('DELETE', `${tokensPath}/${encodeURIComponent(token)}`);
    expect(removed).toHaveLength(1);
    expect(removed[0]?.authorization).toBe(`Bearer ${session.accessToken}`);
  });

  it('opens the Notifications tab when a push is tapped', async () => {
    fakeApi({
      ...base,
      [`GET ${api}/notifications?page=1&pageSize=50`]: { status: 200, body: { page: 1, pageSize: 50, totalItems: 0, unreadCount: 0, items: [] } },
      [`GET ${api}/users/me/blocks?page=1&pageSize=50`]: { status: 200, body: { items: [], totalItems: 0, page: 1, pageSize: 50 } },
    });
    await renderRouter('./src/app', { initialUrl: '/profile' });
    expect(await screen.findByRole('button', { name: 'Sign out' })).toBeVisible();
    // tests/setup.ts mock'u aktif dinleyicileri tutar.
    const listener = (Notifications as unknown as { __responseListeners: ((response: NotificationResponse) => void)[] }).__responseListeners.at(-1);
    const response = { notification: { request: { content: { data: { screen: 'notifications' } } } } } as unknown as NotificationResponse;
    await act(async () => listener?.(response));
    expect(await screen.findByText('Updates about your activities will appear here.')).toBeVisible();
  });
});
