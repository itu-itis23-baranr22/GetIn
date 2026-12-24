import {
  Accuracy,
  getCurrentPositionAsync,
  getForegroundPermissionsAsync,
  hasServicesEnabledAsync,
  requestForegroundPermissionsAsync,
} from 'expo-location';
import { Alert, Linking } from 'react-native';
import { askForLocation } from '../src/location';

const PURPOSE = 'GetIn shows activities near you.';
const here = { lat: 41.0151, lng: 28.9795 };
let answers: string[];
let popups: string[];

beforeEach(() => {
  jest.clearAllMocks();
  answers = [];
  popups = [];
  jest.spyOn(Linking, 'openSettings').mockResolvedValue(undefined);
  jest.spyOn(Alert, 'alert').mockImplementation((title, _text, buttons, options) => {
    popups.push(String(title));
    const answer = answers.shift();
    const button = buttons?.find((item) => item.text === answer);
    if (button) button.onPress?.();
    else options?.onDismiss?.();
  });
});
afterEach(() => jest.restoreAllMocks());

const permission = (status: string, canAskAgain: boolean) =>
  jest.mocked(getForegroundPermissionsAsync).mockResolvedValueOnce({ status, canAskAgain } as never);
const ask = () => askForLocation(PURPOSE, Accuracy.Balanced);

it('explains why before the system permission window', async () => {
  permission('undetermined', true);
  answers = ['Continue'];
  expect(await ask()).toEqual(here);
  expect(popups).toEqual(['Use your location?']);
  expect(jest.mocked(Alert.alert).mock.calls[0]?.[1]).toContain(PURPOSE);
  expect(requestForegroundPermissionsAsync).toHaveBeenCalledTimes(1);
});

it.each([['Not now'], ['(dismissed)']])('does not ask the system after %s', async (answer) => {
  permission('undetermined', true);
  answers = [answer];
  expect(await ask()).toBeNull();
  expect(requestForegroundPermissionsAsync).not.toHaveBeenCalled();
});

it('goes straight to the location when it is already allowed', async () => {
  expect(await ask()).toEqual(here);
  expect(popups).toEqual([]);
});

it('offers the settings when the system will not ask again', async () => {
  permission('denied', false);
  answers = ['Open settings'];
  expect(await ask()).toBeNull();
  expect(popups).toEqual(['Location is off for GetIn']);
  expect(Linking.openSettings).toHaveBeenCalledTimes(1);
  expect(getCurrentPositionAsync).not.toHaveBeenCalled();
});

it('tells when location is turned off or cannot be read', async () => {
  jest.mocked(hasServicesEnabledAsync).mockResolvedValueOnce(false);
  expect(await ask()).toBeNull();
  jest.mocked(getCurrentPositionAsync).mockRejectedValueOnce(new Error('timeout'));
  expect(await ask()).toBeNull();
  expect(popups).toEqual(['Location is turned off', 'Location not found']);
});
