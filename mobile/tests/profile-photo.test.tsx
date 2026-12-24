import { fireEvent } from '@testing-library/react-native';
import * as ImagePicker from 'expo-image-picker';
import { renderRouter, screen } from 'expo-router/testing-library';
import { getItemAsync } from 'expo-secure-store';
import type { CurrentUser } from '../src/api/types';
import { fakeApi } from './fakeApi';
import { authResponses } from './fixtures/auth';
import { validationProblem } from './fixtures/problems';

jest.setTimeout(30_000);
jest.mock('expo-secure-store', () => ({
  deleteItemAsync: jest.fn(),
  getItemAsync: jest.fn(),
  setItemAsync: jest.fn(),
}));

const api = '/api/v1';
const session = authResponses.login.success.body;
const uploadedUrl = 'https://getin-api.onrender.com/api/v1/users/1/photo?v=123';

const baseRoutes = (user: CurrentUser = session.user) => ({
  [`GET ${api}/users/me`]: { status: 200, body: user },
  [`GET ${api}/categories`]: { status: 200, body: { items: [] } },
  [`GET ${api}/users/me/blocks?page=1&pageSize=50`]: {
    status: 200,
    body: { items: [], totalItems: 0, page: 1, pageSize: 50 },
  },
});

beforeEach(() => {
  jest.clearAllMocks();
  jest.mocked(getItemAsync).mockResolvedValue(session.accessToken);
  jest.mocked(ImagePicker.requestMediaLibraryPermissionsAsync).mockResolvedValue({
    granted: true, status: 'granted', canAskAgain: true, expires: 'never',
  } as never);
  jest.mocked(ImagePicker.requestCameraPermissionsAsync).mockResolvedValue({
    granted: true, status: 'granted', canAskAgain: true, expires: 'never',
  } as never);
  jest.mocked(ImagePicker.launchImageLibraryAsync).mockResolvedValue({ canceled: true, assets: null });
  jest.mocked(ImagePicker.launchCameraAsync).mockResolvedValue({ canceled: true, assets: null });
});

describe('profile photo upload (#167)', () => {
  it('picks a photo from the gallery, previews it, and uploads multipart FormData on save', async () => {
    jest.mocked(ImagePicker.launchImageLibraryAsync).mockResolvedValueOnce({
      canceled: false,
      assets: [{
        uri: 'file:///tmp/avatar.jpg',
        mimeType: 'image/jpeg',
        fileName: 'avatar.jpg',
        fileSize: 120_000,
        width: 800,
        height: 800,
      }],
    } as never);
    const backend = fakeApi({
      ...baseRoutes(),
      [`PUT ${api}/users/me/photo`]: { status: 200, body: { ...session.user, photoUrl: uploadedUrl } },
    });

    await renderRouter('./src/app', { initialUrl: '/profile' });
    await fireEvent.press(await screen.findByRole('button', { name: 'Edit profile' }));
    await fireEvent.press(screen.getByRole('button', { name: 'Choose from gallery' }));

    expect(await screen.findByText(/The new photo is uploaded when you save/)).toBeVisible();
    expect(screen.getByLabelText(`${session.user.displayName} profile photo`)).toBeVisible();

    await fireEvent.press(screen.getByRole('button', { name: 'Save profile' }));
    expect(await screen.findByRole('button', { name: 'Edit profile' })).toBeVisible();

    const uploadCalls = backend.callsTo('PUT', `${api}/users/me/photo`);
    expect(uploadCalls).toHaveLength(1);
    expect(uploadCalls[0]?.body).toBeInstanceOf(FormData);
    expect(uploadCalls[0]?.contentType).toBeNull();
    expect(backend.callsTo('PATCH', `${api}/users/me`)).toHaveLength(0);
    expect(screen.getByLabelText(`${session.user.displayName} profile photo`)).toBeVisible();
  });

  it('takes a photo with the camera and uploads it on save', async () => {
    jest.mocked(ImagePicker.launchCameraAsync).mockResolvedValueOnce({
      canceled: false,
      assets: [{
        uri: 'file:///tmp/cam.png',
        mimeType: 'image/png',
        fileName: 'cam.png',
        fileSize: 200_000,
        width: 512,
        height: 512,
      }],
    } as never);
    const backend = fakeApi({
      ...baseRoutes(),
      [`PUT ${api}/users/me/photo`]: { status: 200, body: { ...session.user, photoUrl: uploadedUrl } },
    });

    await renderRouter('./src/app', { initialUrl: '/profile' });
    await fireEvent.press(await screen.findByRole('button', { name: 'Edit profile' }));
    await fireEvent.press(screen.getByRole('button', { name: 'Take a photo' }));
    expect(await screen.findByText(/The new photo is uploaded when you save/)).toBeVisible();

    await fireEvent.press(screen.getByRole('button', { name: 'Save profile' }));
    expect(await screen.findByRole('button', { name: 'Edit profile' })).toBeVisible();
    expect(backend.callsTo('PUT', `${api}/users/me/photo`)).toHaveLength(1);
  });

  it('removes an existing photo on save', async () => {
    const userWithPhoto = { ...session.user, photoUrl: uploadedUrl };
    const backend = fakeApi({
      ...baseRoutes(userWithPhoto),
      [`DELETE ${api}/users/me/photo`]: { status: 204 },
    });

    await renderRouter('./src/app', { initialUrl: '/profile' });
    await fireEvent.press(await screen.findByRole('button', { name: 'Edit profile' }));
    await fireEvent.press(screen.getByRole('button', { name: 'Remove photo' }));
    expect(screen.getByText(/Your photo will be removed when you save/)).toBeVisible();

    await fireEvent.press(screen.getByRole('button', { name: 'Save profile' }));
    expect(await screen.findByRole('button', { name: 'Edit profile' })).toBeVisible();
    expect(backend.callsTo('DELETE', `${api}/users/me/photo`)).toHaveLength(1);
    expect(screen.getByLabelText(`${session.user.displayName} initials`)).toBeVisible();
  });

  it('explains when gallery or camera permission is denied without opening the picker', async () => {
    jest.mocked(ImagePicker.requestMediaLibraryPermissionsAsync).mockResolvedValueOnce({
      granted: false, status: 'denied', canAskAgain: true, expires: 'never',
    } as never);
    jest.mocked(ImagePicker.requestCameraPermissionsAsync).mockResolvedValueOnce({
      granted: false, status: 'denied', canAskAgain: true, expires: 'never',
    } as never);
    fakeApi(baseRoutes());

    await renderRouter('./src/app', { initialUrl: '/profile' });
    await fireEvent.press(await screen.findByRole('button', { name: 'Edit profile' }));

    await fireEvent.press(screen.getByRole('button', { name: 'Choose from gallery' }));
    expect(await screen.findByText('Photo library permission is needed to choose a profile photo.')).toBeVisible();
    expect(ImagePicker.launchImageLibraryAsync).not.toHaveBeenCalled();

    await fireEvent.press(screen.getByRole('button', { name: 'Take a photo' }));
    expect(await screen.findByText('Camera permission is needed to take a profile photo.')).toBeVisible();
    expect(ImagePicker.launchCameraAsync).not.toHaveBeenCalled();
  });

  it('rejects unsupported types and oversized files client-side and surfaces API errors', async () => {
    jest.mocked(ImagePicker.launchImageLibraryAsync)
      .mockResolvedValueOnce({
        canceled: false,
        assets: [{ uri: 'file:///tmp/anim.gif', mimeType: 'image/gif', fileName: 'anim.gif', fileSize: 50_000 }],
      } as never)
      .mockResolvedValueOnce({
        canceled: false,
        assets: [{ uri: 'file:///tmp/huge.jpg', mimeType: 'image/jpeg', fileName: 'huge.jpg', fileSize: 6 * 1024 * 1024 }],
      } as never)
      .mockResolvedValueOnce({
        canceled: false,
        assets: [{ uri: 'file:///tmp/fake.jpg', mimeType: 'image/jpeg', fileName: 'fake.jpg', fileSize: 1000 }],
      } as never);

    const backend = fakeApi({
      ...baseRoutes(),
      [`PUT ${api}/users/me/photo`]: validationProblem(`${api}/users/me/photo`, {
        field: 'file', code: 'invalid_image', message: 'The uploaded file is not a valid JPG or PNG image.',
      }),
    });

    await renderRouter('./src/app', { initialUrl: '/profile' });
    await fireEvent.press(await screen.findByRole('button', { name: 'Edit profile' }));

    await fireEvent.press(screen.getByRole('button', { name: 'Choose from gallery' }));
    expect(await screen.findByText('Choose a JPG or PNG image.')).toBeVisible();

    await fireEvent.press(screen.getByRole('button', { name: 'Choose from gallery' }));
    expect(await screen.findByText('Photo must be 5 MB or smaller.')).toBeVisible();
    expect(backend.callsTo('PUT', `${api}/users/me/photo`)).toHaveLength(0);

    await fireEvent.press(screen.getByRole('button', { name: 'Choose from gallery' }));
    await fireEvent.press(screen.getByRole('button', { name: 'Save profile' }));
    expect(await screen.findByText('The uploaded file is not a valid JPG or PNG image.')).toBeVisible();
    expect(screen.getByRole('button', { name: 'Save profile' })).toBeVisible();
  });
});
