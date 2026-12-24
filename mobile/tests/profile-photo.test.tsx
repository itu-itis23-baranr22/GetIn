import { act, fireEvent } from '@testing-library/react-native';
import { Alert } from 'react-native';
import { renderRouter, screen } from 'expo-router/testing-library';
import { launchCameraAsync, launchImageLibraryAsync, requestCameraPermissionsAsync } from 'expo-image-picker';
import { getItemAsync } from 'expo-secure-store';
import { fakeApi } from './fakeApi';
import { validationProblem } from './fixtures/problems';
import { ece, session } from './fixtures/ratings';

jest.setTimeout(30_000);
jest.mock('expo-secure-store', () => ({
  deleteItemAsync: jest.fn(),
  getItemAsync: jest.fn(),
  setItemAsync: jest.fn(),
}));

const { __context: manipulator } = jest.requireMock('expo-image-manipulator') as {
  __context: { crop: jest.Mock; resize: jest.Mock };
};
const api = '/api/v1';
const photoUrl = `${api}/photos/44444444-4444-4444-8444-444444444444`;
const upload = `PUT ${api}/users/me/photo`;

beforeEach(() => {
  jest.clearAllMocks();
  jest.mocked(getItemAsync).mockResolvedValue(session.accessToken);
});

function setup(extra: Record<string, unknown> = {}, user: object = session.user) {
  return fakeApi({
    [`GET ${api}/users/me`]: { status: 200, body: user },
    [`GET ${api}/users/me/blocks?page=1&pageSize=100`]: { status: 200, body: { page: 1, pageSize: 100, totalItems: 0, items: [] } },
    [`GET ${api}/universities`]: { status: 200, body: { items: [] } },
    ...extra,
  } as never);
}

/** Düğmeye basar; açılan "nereden" penceresinde `answer`ı seçer, sonraki pencereleri yok sayar. */
async function press(name: string, answer: string) {
  const popup = jest.spyOn(Alert, 'alert').mockImplementation(() => undefined);
  await fireEvent.press(await screen.findByRole('button', { name }));
  const button = popup.mock.calls.at(-1)![2]!.find((item) => item.text === answer)!;
  await act(async () => button.onPress?.());
  return popup;
}

it('uploads a photo from the gallery and shows it (US-04)', async () => {
  const backend = setup({ [upload]: { status: 200, body: { ...session.user, photoUrl } } });
  await renderRouter('./src/app', { initialUrl: '/profile' });
  await press('Add photo', 'Choose from gallery');

  const image = await screen.findByLabelText(`Photo of ${session.user.displayName}`);
  expect(image.props.source).toMatchObject({ uri: `http://localhost:8000${photoUrl}` });
  const form = backend.callsTo('PUT', `${api}/users/me/photo`)[0]?.body as unknown as { get: (name: string) => unknown };
  expect(form.get('file')).toBe('file:///small.jpg');
  expect(manipulator.resize).toHaveBeenCalledWith({ width: 512, height: 512 });
  expect(manipulator.crop).not.toHaveBeenCalled();
  expect(screen.getByRole('button', { name: 'Change photo' })).toBeVisible();
});

it('crops a photo that is not square and does nothing when cancelled', async () => {
  const backend = setup({ [upload]: { status: 200, body: { ...session.user, photoUrl } } });
  await renderRouter('./src/app', { initialUrl: '/profile' });
  jest.mocked(launchImageLibraryAsync).mockResolvedValueOnce({ canceled: true, assets: null });
  await press('Add photo', 'Choose from gallery');
  expect(backend.callsTo('PUT', `${api}/users/me/photo`)).toHaveLength(0);

  jest.mocked(launchImageLibraryAsync).mockResolvedValueOnce({
    canceled: false, assets: [{ uri: 'file:///wide.jpg', width: 400, height: 300 }],
  } as never);
  await press('Add photo', 'Choose from gallery');
  await screen.findByRole('button', { name: 'Change photo' });
  expect(manipulator.crop).toHaveBeenCalledWith({ originX: 50, originY: 0, width: 300, height: 300 });
  expect(manipulator.resize).not.toHaveBeenCalled();
});

it('takes a photo with the camera, or explains when the camera is blocked', async () => {
  const backend = setup({ [upload]: { status: 200, body: { ...session.user, photoUrl } } });
  await renderRouter('./src/app', { initialUrl: '/profile' });
  jest.mocked(requestCameraPermissionsAsync).mockResolvedValueOnce({ granted: false, canAskAgain: false } as never);
  const popup = await press('Add photo', 'Take a photo');
  expect(popup).toHaveBeenLastCalledWith('Camera is off for GetIn', expect.any(String), expect.any(Array));
  expect(launchCameraAsync).not.toHaveBeenCalled();

  await press('Add photo', 'Take a photo');
  await screen.findByRole('button', { name: 'Change photo' });
  expect(launchCameraAsync).toHaveBeenCalledTimes(1);
  expect(backend.callsTo('PUT', `${api}/users/me/photo`)).toHaveLength(1);
});

it('removes the photo and shows a server error', async () => {
  const backend = setup({
    [upload]: validationProblem(`${api}/users/me/photo`, { field: 'file', code: 'photo_too_large', message: 'The photo must be at most 5 MB.' }),
    [`DELETE ${api}/users/me/photo`]: { status: 204 },
  }, { ...session.user, photoUrl });
  await renderRouter('./src/app', { initialUrl: '/profile' });
  await press('Change photo', 'Choose from gallery');
  expect(await screen.findByText('The photo must be at most 5 MB.')).toBeVisible();

  await fireEvent.press(screen.getByRole('button', { name: 'Remove photo' }));
  expect(await screen.findByRole('button', { name: 'Add photo' })).toBeVisible();
  expect(backend.callsTo('DELETE', `${api}/users/me/photo`)).toHaveLength(1);
});

it('copes with a server that has no photo endpoints yet', async () => {
  const missing = (method: string, status: number) => ({ [`${method} ${api}/users/me/photo`]: { status, body: { detail: 'Method Not Allowed' } } });
  const backend = setup({
    ...missing('PUT', 405), ...missing('DELETE', 404), [`PATCH ${api}/users/me`]: { status: 200, body: session.user },
  }, { ...session.user, photoUrl: 'https://example.com/a.png' });
  await renderRouter('./src/app', { initialUrl: '/profile' });
  await press('Change photo', 'Choose from gallery');
  expect(await screen.findByText('Photo upload is not available on the server yet.')).toBeVisible();

  await fireEvent.press(screen.getByRole('button', { name: 'Remove photo' }));
  expect(await screen.findByRole('button', { name: 'Add photo' })).toBeVisible();
  expect(backend.callsTo('PATCH', `${api}/users/me`)[0]?.body).toEqual({ photoUrl: null });
});

it('shows photo and interests on another profile', async () => {
  setup({
    [`GET ${api}/users/${ece.id}`]: {
      status: 200,
      body: {
        ...ece, photoUrl: 'https://example.com/ece.png', bio: null, memberSince: '2030-01-01T12:00:00+03:00', isBlockedByMe: false,
        interests: [{ categoryId: 'c1', categoryName: 'Hiking', experienceLevel: 'beginner' }],
      },
    },
  });
  await renderRouter('./src/app', { initialUrl: `/users/${ece.id}` });
  expect((await screen.findByLabelText('Photo of Ece Kaya')).props.source).toEqual({ uri: 'https://example.com/ece.png' });
  expect(screen.getByText('Hiking · beginner')).toBeVisible();
});
