import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { CurrentUser } from '@/lib/auth-api'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

const HIKING = '22222222-2222-4222-8222-222222222222'
const CHESS = '33333333-3333-4333-8333-333333333333'
const CATEGORIES = {
  items: [
    { id: HIKING, name: 'Hiking', description: 'Trails' },
    { id: CHESS, name: 'Chess', description: 'Boards' },
  ],
}

/** Giriş yapmış açılış + kategori listesi; `extra` ile PATCH gibi ek uçlar eklenir. */
function setup(user: CurrentUser = USER, extra: Parameters<typeof stubApi>[0] = {}) {
  startSignedIn()
  return stubApi({
    'GET /users/me': jsonResponse(user),
    'GET /categories': jsonResponse(CATEGORIES),
    ...extra,
  })
}

const save = () => userEvent.click(screen.getByRole('button', { name: 'Save changes' }))

async function openEditor(user: CurrentUser = USER, extra: Parameters<typeof stubApi>[0] = {}) {
  const fetchMock = setup(user, extra)
  const router = renderApp('/profile/edit')
  await screen.findByRole('heading', { name: 'Edit profile' })
  await waitFor(() =>
    expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith('/categories'))).toBe(true),
  )
  return { fetchMock, router }
}

function patchBodies(fetchMock: ReturnType<typeof setup>) {
  return fetchMock.mock.calls
    .filter(([, init]) => init?.method === 'PATCH')
    .map(([, init]) => JSON.parse(init!.body as string))
}

describe('ProfileEditPage', () => {
  it('profil sayfasındaki "Edit profile" düğmesi düzenleme ekranını açar', async () => {
    setup()
    renderApp('/profile')

    await userEvent.click(await screen.findByRole('link', { name: 'Edit profile' }))

    expect(await screen.findByRole('heading', { name: 'Edit profile' })).toBeInTheDocument()
    expect(screen.getByLabelText('Display name')).toHaveValue('Ada Lovelace')
  })

  it('giriş yapmamış ziyaretçiyi girişe yönlendirir', async () => {
    stubApi({})
    renderApp('/profile/edit')

    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
  })

  it('alanları doğrular ve istek göndermez', async () => {
    const { fetchMock } = await openEditor()
    const before = fetchMock.mock.calls.length

    await userEvent.clear(screen.getByLabelText('Display name'))
    await userEvent.click(screen.getByLabelText('Bio'))
    await userEvent.paste('x'.repeat(501))
    await save()

    expect(screen.getByText('Enter your display name.')).toBeInTheDocument()
    expect(screen.getByText('Bio must be at most 500 characters.')).toBeInTheDocument()
    expect(fetchMock.mock.calls.length).toBe(before)
  })

  it('60 karakterden uzun görünen adı reddeder', async () => {
    await openEditor()
    await userEvent.clear(screen.getByLabelText('Display name'))
    await userEvent.click(screen.getByLabelText('Display name'))
    await userEvent.paste('a'.repeat(61))
    await save()

    expect(screen.getByText('Display name must be at most 60 characters.')).toBeInTheDocument()
  })

  it('aynı kategoriyi iki kez seçmeye izin vermez', async () => {
    const { fetchMock } = await openEditor()
    const before = fetchMock.mock.calls.length

    await userEvent.click(screen.getByRole('button', { name: 'Add interest' }))
    await userEvent.click(screen.getByRole('button', { name: 'Add interest' }))
    const categories = screen.getAllByLabelText('Category')
    await userEvent.selectOptions(categories[0], 'Hiking')
    await userEvent.selectOptions(categories[1], 'Hiking')
    await save()

    expect(screen.getByText('Each category can be chosen only once.')).toBeInTheDocument()
    expect(fetchMock.mock.calls.length).toBe(before)
  })

  it('kategori seçilmemiş ilgi alanını reddeder', async () => {
    await openEditor()
    await userEvent.click(screen.getByRole('button', { name: 'Add interest' }))
    await save()

    expect(screen.getByText('Choose a category for every interest.')).toBeInTheDocument()
  })

  it('en fazla 20 ilgi alanı eklenebilir', async () => {
    const interests = Array.from({ length: 20 }, (_, i) => ({
      categoryId: `cat-${i}`,
      categoryName: `Cat ${i}`,
      experienceLevel: 'beginner' as const,
    }))
    await openEditor({ ...USER, interests })

    expect(screen.getByRole('button', { name: 'Add interest' })).toBeDisabled()
  })

  it('US-04-S1: seviyeli ilgi alanı ekler ve profilde "Hiking · Intermediate" gösterir', async () => {
    const saved: CurrentUser = {
      ...USER,
      interests: [{ categoryId: HIKING, categoryName: 'Hiking', experienceLevel: 'intermediate' }],
    }
    const { fetchMock, router } = await openEditor(USER, { 'PATCH /users/me': jsonResponse(saved) })

    await userEvent.click(screen.getByRole('button', { name: 'Add interest' }))
    await userEvent.selectOptions(screen.getByLabelText('Category'), 'Hiking')
    await userEvent.selectOptions(screen.getByLabelText('Level'), 'Intermediate')
    await save()

    expect(await screen.findByText('Hiking · Intermediate')).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/profile')
    // Yalnızca değişen alan gider; ilgi alanları listenin tamamıdır.
    expect(patchBodies(fetchMock)).toEqual([
      { interests: [{ categoryId: HIKING, experienceLevel: 'intermediate' }] },
    ])
  })

  it('US-04-S2: ad ve bio’yu günceller, yeni değerler profilde görünür', async () => {
    const saved: CurrentUser = { ...USER, displayName: 'Ada B.', bio: 'Loves trails.' }
    const { fetchMock } = await openEditor(USER, { 'PATCH /users/me': jsonResponse(saved) })

    await userEvent.clear(screen.getByLabelText('Display name'))
    await userEvent.type(screen.getByLabelText('Display name'), '  Ada B.  ')
    await userEvent.type(screen.getByLabelText('Bio'), 'Loves trails.')
    await save()

    expect(await screen.findByRole('heading', { name: 'Ada B.' })).toBeInTheDocument()
    expect(screen.getByText('Loves trails.')).toBeInTheDocument()
    expect(patchBodies(fetchMock)).toEqual([{ displayName: 'Ada B.', bio: 'Loves trails.' }])
  })

  it('bio boşaltılırsa null gönderilir; photoUrl PATCH ile hiç gönderilmez (#167)', async () => {
    const start: CurrentUser = { ...USER, bio: 'Old bio', photoUrl: 'https://example.com/a.png' }
    const { fetchMock } = await openEditor(start, {
      'PATCH /users/me': jsonResponse({ ...start, bio: null }),
    })

    await userEvent.clear(screen.getByLabelText('Bio'))
    await save()

    await screen.findByRole('heading', { name: 'Ada Lovelace' })
    expect(patchBodies(fetchMock)).toEqual([{ bio: null }])
  })

  it('ilgi alanı kaldırılınca boş liste gönderilir', async () => {
    const start: CurrentUser = {
      ...USER,
      interests: [{ categoryId: HIKING, categoryName: 'Hiking', experienceLevel: 'beginner' }],
    }
    const { fetchMock } = await openEditor(start, {
      'PATCH /users/me': jsonResponse({ ...start, interests: [] }),
    })

    await userEvent.click(screen.getByRole('button', { name: 'Remove interest 1' }))
    await save()

    await screen.findByText('No interests added yet.')
    expect(patchBodies(fetchMock)).toEqual([{ interests: [] }])
  })

  it('değişiklik yoksa istek göndermeden profile döner', async () => {
    const { fetchMock, router } = await openEditor()

    await save()

    await waitFor(() => expect(router.state.location.pathname).toBe('/profile'))
    expect(patchBodies(fetchMock)).toEqual([])
  })

  it('US-04-S3: sunucunun 422 alan hatasını formda gösterir', async () => {
    const start: CurrentUser = {
      ...USER,
      interests: [{ categoryId: HIKING, categoryName: 'Hiking', experienceLevel: 'beginner' }],
    }
    const { router } = await openEditor(start, {
      'PATCH /users/me': problem(422, 'VALIDATION_FAILED', 'Check the highlighted fields.', [
        {
          field: 'interests[0].experienceLevel',
          code: 'enum',
          message: 'Experience level must be beginner, intermediate or advanced.',
        },
        { field: 'displayName', code: 'value_error', message: 'Display name must contain visible characters.' },
      ]),
    })

    await userEvent.selectOptions(screen.getByLabelText('Level'), 'Advanced')
    await save()

    expect(
      await screen.findByText('Experience level must be beginner, intermediate or advanced.'),
    ).toBeInTheDocument()
    expect(screen.getByText('Display name must contain visible characters.')).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/profile/edit')
    expect(screen.getByRole('button', { name: 'Save changes' })).toBeEnabled()
  })

  it('diğer hatalarda genel mesajı gösterir ve formda kalır', async () => {
    const { router } = await openEditor(USER, {
      'PATCH /users/me': problem(500, 'INTERNAL_ERROR', 'Something went wrong on our side.'),
    })

    await userEvent.type(screen.getByLabelText('Bio'), 'Hello')
    await save()

    expect(await screen.findByRole('alert')).toHaveTextContent('Something went wrong on our side.')
    expect(router.state.location.pathname).toBe('/profile/edit')
  })

  it('kategori listesi alınamazsa hata gösterir', async () => {
    startSignedIn()
    stubApi({
      'GET /users/me': jsonResponse(USER),
      'GET /categories': problem(500, 'INTERNAL_ERROR', 'Categories are unavailable.'),
    })
    renderApp('/profile/edit')

    expect(await screen.findByRole('alert')).toHaveTextContent('Categories are unavailable.')
  })

  it('bio incelemedeyse hem profilde hem düzenleme ekranında bunu belirtir', async () => {
    const reviewed: CurrentUser = { ...USER, bio: 'Pending words', bioStatus: 'under_review' }
    setup(reviewed)
    const router = renderApp('/profile')

    expect(await screen.findByText(/under review and is not shown to other members/)).toBeInTheDocument()

    await router.navigate('/profile/edit')
    expect(
      await screen.findByText(/Your current bio is under review and is not shown to other members/),
    ).toBeInTheDocument()
    expect(screen.getByLabelText('Bio')).toHaveValue('Pending words')
  })
})

describe('#167: profil fotoğrafı yükleme', () => {
  const SAVED_URL = 'http://localhost:8000/api/v1/users/u/photo?v=abc123'
  const OLD_URL = 'https://example.com/old.png'
  const photoField = () => screen.getByLabelText(/^Choose a (new )?photo$/)
  const file = (name: string, type: string, size = 1024) => new File([new Uint8Array(size)], name, { type })
  const photoCalls = (fetchMock: ReturnType<typeof setup>) =>
    fetchMock.mock.calls
      .filter(([url]) => String(url).endsWith('/users/me/photo'))
      .map(([, init]) => ({ method: init?.method, body: init?.body, headers: new Headers(init?.headers) }))
  let previews = 0

  beforeEach(() => {
    previews = 0
    // jsdom'da Object URL yok.
    URL.createObjectURL = vi.fn(() => `blob:preview-${++previews}`)
    URL.revokeObjectURL = vi.fn()
  })

  it('"Photo link" alanı yok; fotoğraf yoksa baş harfler ve ipucu görünür, "Remove photo" görünmez', async () => {
    await openEditor()

    expect(screen.queryByLabelText('Photo link')).not.toBeInTheDocument()
    expect(photoField()).toHaveAttribute('type', 'file')
    expect(photoField()).toHaveAttribute('accept', 'image/jpeg,image/png')
    expect(screen.getByText(/JPG or PNG, up to 5 MB\./)).toBeInTheDocument()
    expect(screen.queryByRole('img', { name: 'Photo of Ada Lovelace' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Remove photo' })).not.toBeInTheDocument()
  })

  it.each([
    ['me.jpg', 'image/jpeg'],
    ['me.png', 'image/png'],
  ])('geçerli %s önizlenir, "Save"e basınca FormData ile yüklenir ve profilde görünür', async (name, type) => {
    const { fetchMock, router } = await openEditor(USER, {
      'PUT /users/me/photo': jsonResponse({ ...USER, photoUrl: SAVED_URL }),
    })
    const chosen = file(name, type)

    await userEvent.upload(photoField(), chosen)
    expect(screen.getByRole('img', { name: 'Photo of Ada Lovelace' })).toHaveAttribute('src', 'blob:preview-1')
    expect(screen.getByText(/The new photo is uploaded when you save\./)).toBeInTheDocument()
    // Seçmek istek göndermez.
    expect(photoCalls(fetchMock)).toHaveLength(0)

    await save()

    await waitFor(() => expect(router.state.location.pathname).toBe('/profile'))
    const [call] = photoCalls(fetchMock)
    expect(call!.method).toBe('PUT')
    expect(call!.body).toBeInstanceOf(FormData)
    expect((call!.body as FormData).get('file')).toBe(chosen)
    expect(call!.headers.has('Content-Type')).toBe(false)
    expect(patchBodies(fetchMock)).toEqual([])
    expect(await screen.findByRole('img', { name: 'Photo of Ada Lovelace' })).toHaveAttribute('src', SAVED_URL)
    // Önizleme adresi sayfadan çıkınca bırakılır.
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:preview-1')
  })

  it('JPEG ya da PNG olmayan dosyayı reddeder, istek göndermez', async () => {
    const { fetchMock } = await openEditor()

    // Tarayıcının accept filtresini atlayan seçim (ör. "All files").
    await userEvent.setup({ applyAccept: false }).upload(photoField(), file('me.gif', 'image/gif'))

    expect(screen.getByText('Upload a JPEG or PNG image.')).toBeInTheDocument()
    expect(photoField()).toHaveAttribute('aria-invalid', 'true')
    expect(screen.queryByRole('img', { name: 'Photo of Ada Lovelace' })).not.toBeInTheDocument()
    await save()
    expect(photoCalls(fetchMock)).toHaveLength(0)
  })

  it('5 MB üstü dosyayı reddeder', async () => {
    const { fetchMock } = await openEditor()

    await userEvent.upload(photoField(), file('big.jpg', 'image/jpeg', 5 * 1024 * 1024 + 1))

    expect(screen.getByText('The photo can be at most 5 MB.')).toBeInTheDocument()
    expect(URL.createObjectURL).not.toHaveBeenCalled()
    await save()
    expect(photoCalls(fetchMock)).toHaveLength(0)
  })

  it('sunucunun "file" hatasını alanın altında gösterir ve formda kalır', async () => {
    const { router } = await openEditor(USER, {
      'PUT /users/me/photo': problem(422, 'VALIDATION_FAILED', 'Check the highlighted fields.', [
        { field: 'file', code: 'value_error', message: 'Upload a JPEG or PNG image.' },
      ]),
    })

    await userEvent.upload(photoField(), file('renamed.jpg', 'image/jpeg'))
    await save()

    expect(await screen.findByText('Upload a JPEG or PNG image.')).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/profile/edit')
    expect(screen.getByRole('button', { name: 'Save changes' })).toBeEnabled()
  })

  it('"Remove photo" fotoğrafı "Save"de siler; "Keep photo" vazgeçer', async () => {
    const { fetchMock, router } = await openEditor({ ...USER, photoUrl: SAVED_URL }, {
      'DELETE /users/me/photo': new Response(null, { status: 204 }),
    })
    expect(screen.getByRole('img', { name: 'Photo of Ada Lovelace' })).toHaveAttribute('src', SAVED_URL)

    await userEvent.click(screen.getByRole('button', { name: 'Remove photo' }))
    expect(screen.getByText(/Your photo will be removed when you save\./)).toBeInTheDocument()
    expect(screen.queryByRole('img', { name: 'Photo of Ada Lovelace' })).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Keep photo' }))
    expect(screen.getByRole('img', { name: 'Photo of Ada Lovelace' })).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Remove photo' }))
    await save()

    await waitFor(() => expect(router.state.location.pathname).toBe('/profile'))
    expect(photoCalls(fetchMock).map((call) => call.method)).toEqual(['DELETE'])
    expect(screen.queryByRole('img', { name: 'Photo of Ada Lovelace' })).not.toBeInTheDocument()
  })

  it('"Cancel" hiçbir şeyi göndermez ve değiştirmez', async () => {
    const { fetchMock, router } = await openEditor({ ...USER, photoUrl: OLD_URL })

    await userEvent.upload(photoField(), file('me.jpg', 'image/jpeg'))
    await userEvent.click(screen.getByRole('link', { name: 'Cancel' }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/profile'))
    expect(photoCalls(fetchMock)).toHaveLength(0)
    expect(patchBodies(fetchMock)).toEqual([])
    expect(screen.getByRole('img', { name: 'Photo of Ada Lovelace' })).toHaveAttribute('src', OLD_URL)
  })

  it('eski dış bağlantılı fotoğraf görünmeye devam eder', async () => {
    await openEditor({ ...USER, photoUrl: OLD_URL })

    expect(screen.getByRole('img', { name: 'Photo of Ada Lovelace' })).toHaveAttribute('src', OLD_URL)
    expect(screen.getByRole('button', { name: 'Remove photo' })).toBeInTheDocument()
  })

  it('fotoğraf kaydedilip diğer alanlar hata verirse bunu söyler; tekrar kaydederken fotoğraf yeniden yüklenmez', async () => {
    let patchFails = true
    const { fetchMock, router } = await openEditor(USER, {
      'PATCH /users/me': () =>
        patchFails
          ? problem(422, 'VALIDATION_FAILED', 'Check the highlighted fields.', [
              { field: 'displayName', code: 'value_error', message: 'Display name must contain visible characters.' },
            ])
          : jsonResponse({ ...USER, displayName: 'Ada B.', photoUrl: SAVED_URL }),
      'PUT /users/me/photo': () => jsonResponse({ ...USER, photoUrl: SAVED_URL }),
    })

    await userEvent.clear(screen.getByLabelText('Display name'))
    await userEvent.type(screen.getByLabelText('Display name'), 'Ada B.')
    await userEvent.upload(photoField(), file('me.jpg', 'image/jpeg'))
    await save()

    expect(await screen.findByRole('status')).toHaveTextContent(
      'Your photo was saved. Your other changes were not saved: fix them and save again.',
    )
    expect(screen.getByText('Display name must contain visible characters.')).toBeInTheDocument()
    expect(screen.getByRole('img', { name: /^Photo of/ })).toHaveAttribute('src', SAVED_URL)
    expect(router.state.location.pathname).toBe('/profile/edit')

    patchFails = false
    await save()

    await waitFor(() => expect(router.state.location.pathname).toBe('/profile'))
    expect(photoCalls(fetchMock)).toHaveLength(1)
    expect(patchBodies(fetchMock)).toEqual([{ displayName: 'Ada B.' }, { displayName: 'Ada B.' }])
  })

  it('diğer alanlar kaydedilip fotoğraf hata verirse bunu söyler; tekrar kaydederken alanlar yeniden gönderilmez', async () => {
    let photoFails = true
    const { fetchMock, router } = await openEditor(USER, {
      'PATCH /users/me': () => jsonResponse({ ...USER, bio: 'Loves trails.' }),
      'PUT /users/me/photo': () =>
        photoFails
          ? problem(500, 'INTERNAL_ERROR', 'Something went wrong on our side.')
          : jsonResponse({ ...USER, bio: 'Loves trails.', photoUrl: SAVED_URL }),
    })

    await userEvent.type(screen.getByLabelText('Bio'), 'Loves trails.')
    await userEvent.upload(photoField(), file('me.png', 'image/png'))
    await save()

    expect(await screen.findByRole('status')).toHaveTextContent(
      'Your profile details were saved. Your photo was not saved: see the message under the photo.',
    )
    expect(screen.getByText('Something went wrong on our side.')).toBeInTheDocument()
    // Seçilen dosya korunur, tekrar denenebilir.
    expect(screen.getByRole('img', { name: 'Photo of Ada Lovelace' })).toHaveAttribute('src', 'blob:preview-1')

    photoFails = false
    await save()

    await waitFor(() => expect(router.state.location.pathname).toBe('/profile'))
    expect(patchBodies(fetchMock)).toEqual([{ bio: 'Loves trails.' }])
    expect(photoCalls(fetchMock)).toHaveLength(2)
    expect(await screen.findByRole('img', { name: 'Photo of Ada Lovelace' })).toHaveAttribute('src', SAVED_URL)
  })

  it('seçimden vazgeçince önizleme adresi bırakılır', async () => {
    await openEditor()

    await userEvent.upload(photoField(), file('me.jpg', 'image/jpeg'))
    await userEvent.click(screen.getByRole('button', { name: 'Don’t use this photo' }))

    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:preview-1')
    expect(screen.queryByRole('img', { name: 'Photo of Ada Lovelace' })).not.toBeInTheDocument()
  })
})
