import { fireEvent } from '@testing-library/react-native';
import { renderRouter, screen } from 'expo-router/testing-library';
import * as Location from 'expo-location';
import { getItemAsync } from 'expo-secure-store';
import { Alert, Linking, type AlertButton } from 'react-native';
import type { ListingSummary } from '../src/api/types';
import { fakeApi } from './fakeApi';
import { listing, mert, session } from './fixtures/ratings';

jest.setTimeout(30_000);
jest.mock('expo-secure-store', () => ({
  deleteItemAsync: jest.fn(),
  getItemAsync: jest.fn(),
  setItemAsync: jest.fn(),
}));

const api = '/api/v1';

function summary(id: string, title: string, extra: Partial<ListingSummary> = {}): ListingSummary {
  const { description: _d, exactLocation: _e, requirements: _r, restrictedUniversity: _u, viewer: _v,
    createdAt: _c, updatedAt: _up, cancelledAt: _x, cancelReason: _cr, ...rest } = listing('none', mert, { status: 'open' });
  return { ...rest, id, title, ...extra };
}

beforeEach(() => {
  jest.clearAllMocks();
  jest.mocked(getItemAsync).mockResolvedValue(session.accessToken);
  jest.mocked(Location.hasServicesEnabledAsync).mockResolvedValue(true);
  jest.mocked(Location.requestForegroundPermissionsAsync).mockResolvedValue({ status: 'granted', canAskAgain: true } as never);
  jest.mocked(Location.getCurrentPositionAsync).mockResolvedValue({ coords: { latitude: 41.0151, longitude: 28.9795 } } as never);
});
afterEach(() => {
  jest.restoreAllMocks();
});

const discoverBase = () => fakeApi({
  [`GET ${api}/users/me`]: { status: 200, body: session.user },
  [`GET ${api}/recommendations`]: { status: 200, body: { basis: 'interests', items: [] } },
  [`GET ${api}/categories`]: { status: 200, body: { items: [] } },
  [`GET ${api}/listings?page=1&pageSize=20`]: { status: 200, body: { page: 1, pageSize: 20, totalItems: 1, items: [summary('l1', 'Morning hike')] } },
  [`GET ${api}/listings?lat=41.01510&lng=28.97950&page=1&pageSize=20`]: {
    status: 200,
    body: { page: 1, pageSize: 20, totalItems: 1, items: [summary('l1', 'Morning hike', { distanceKm: 3 })] },
  },
});

const listingFormBase = () => fakeApi({
  [`GET ${api}/users/me`]: { status: 200, body: session.user },
  [`GET ${api}/categories`]: { status: 200, body: { items: [] } },
  [`GET ${api}/universities`]: { status: 200, body: { items: [] } },
});

describe('location permission explanation and alerts (#168)', () => {
  it('does not ask for OS permission when user taps "Not now" on Discover', async () => {
    discoverBase();
    const alertSpy = jest.spyOn(Alert, 'alert').mockImplementation((_title, _msg, buttons) => {
      buttons?.find((b) => b.text === 'Not now')?.onPress?.();
    });

    await renderRouter('./src/app', { initialUrl: '/' });
    await screen.findByRole('link', { name: 'Morning hike' });
    await fireEvent.press(screen.getByRole('button', { name: 'Use my location' }));

    expect(alertSpy).toHaveBeenCalledTimes(1);
    expect(alertSpy.mock.calls[0]?.[1]).toContain('GetIn uses your location only to show activities near you. It is not shared with other users.');
    expect(Location.requestForegroundPermissionsAsync).not.toHaveBeenCalled();
    expect(screen.queryByText(/Location is off/)).toBeNull();
  });

  it('explains before requesting permission and uses location when granted on ListingForm', async () => {
    listingFormBase();
    const order: string[] = [];
    jest.spyOn(Alert, 'alert').mockImplementation((_title, msg, buttons) => {
      order.push(`alert:${msg}`);
      buttons?.find((b) => b.text === 'Continue')?.onPress?.();
    });
    jest.mocked(Location.requestForegroundPermissionsAsync).mockImplementation(async () => {
      order.push('os-permission');
      return { status: 'granted', canAskAgain: true } as never;
    });

    await renderRouter('./src/app', { initialUrl: '/listings/new' });
    await fireEvent.press(await screen.findByRole('button', { name: 'Use my location' }));

    expect(await screen.findByText('41.01510, 28.97950')).toBeVisible();
    expect(order[0]).toContain('GetIn uses your location only to set the meeting point. It is not shared with other users.');
    expect(order[1]).toBe('os-permission');
  });

  it('shows map fallback alert without Open settings when denied with canAskAgain=true', async () => {
    discoverBase();
    jest.mocked(Location.requestForegroundPermissionsAsync).mockResolvedValueOnce({ status: 'denied', canAskAgain: true } as never);
    const alerts: { title?: string | null; message?: string | null; buttons?: AlertButton[] }[] = [];
    jest.spyOn(Alert, 'alert').mockImplementation((title, message, buttons) => {
      alerts.push({ title, message, buttons });
      buttons?.find((b) => b.text === 'Continue')?.onPress?.();
    });

    await renderRouter('./src/app', { initialUrl: '/' });
    await screen.findByRole('link', { name: 'Morning hike' });
    await fireEvent.press(screen.getByRole('button', { name: 'Use my location' }));

    expect(await screen.findByText(/Location is off/)).toBeVisible();
    expect(alerts).toHaveLength(2);
    expect(alerts[1]?.message).toContain('map');
    expect(alerts[1]?.buttons?.some((b) => b.text === 'Open settings')).toBe(false);
  });

  it('offers Open settings when permission is permanently denied (canAskAgain=false)', async () => {
    listingFormBase();
    jest.mocked(Location.requestForegroundPermissionsAsync).mockResolvedValueOnce({ status: 'denied', canAskAgain: false } as never);
    const openSettingsSpy = jest.spyOn(Linking, 'openSettings').mockResolvedValue();
    const alerts: { title?: string | null; message?: string | null; buttons?: AlertButton[] }[] = [];
    jest.spyOn(Alert, 'alert').mockImplementation((title, message, buttons) => {
      alerts.push({ title, message, buttons });
      buttons?.find((b) => b.text === 'Continue')?.onPress?.();
    });

    await renderRouter('./src/app', { initialUrl: '/listings/new' });
    await fireEvent.press(await screen.findByRole('button', { name: 'Use my location' }));

    expect(await screen.findByText(/Location is off/)).toBeVisible();
    const deniedAlert = alerts[1];
    expect(deniedAlert?.message).toContain('map');
    const settingsButton = deniedAlert?.buttons?.find((b) => b.text === 'Open settings');
    expect(settingsButton).toBeDefined();
    settingsButton?.onPress?.();
    expect(openSettingsSpy).toHaveBeenCalledTimes(1);
  });

  it('alerts clearly when location services are off or position cannot be read', async () => {
    listingFormBase();
    jest.mocked(Location.hasServicesEnabledAsync).mockResolvedValueOnce(false);
    const alerts: { title?: string | null; message?: string | null }[] = [];
    jest.spyOn(Alert, 'alert').mockImplementation((title, message, buttons) => {
      alerts.push({ title, message });
      buttons?.find((b) => b.text === 'Continue')?.onPress?.();
    });

    await renderRouter('./src/app', { initialUrl: '/listings/new' });
    await fireEvent.press(await screen.findByRole('button', { name: 'Use my location' }));

    expect(await screen.findByText(/Location is off/)).toBeVisible();
    expect(alerts[1]?.title).toBe('Location services are off');
    expect(Location.getCurrentPositionAsync).not.toHaveBeenCalled();
  });

  it('alerts clearly when getCurrentPositionAsync fails', async () => {
    discoverBase();
    jest.mocked(Location.getCurrentPositionAsync).mockRejectedValueOnce(new Error('GPS timeout'));
    const alerts: { title?: string | null; message?: string | null }[] = [];
    jest.spyOn(Alert, 'alert').mockImplementation((title, message, buttons) => {
      alerts.push({ title, message });
      buttons?.find((b) => b.text === 'Continue')?.onPress?.();
    });

    await renderRouter('./src/app', { initialUrl: '/' });
    await screen.findByRole('link', { name: 'Morning hike' });
    await fireEvent.press(screen.getByRole('button', { name: 'Use my location' }));

    expect(await screen.findByText(/Location is off/)).toBeVisible();
    expect(alerts[1]?.title).toBe('Location unavailable');
  });
});
