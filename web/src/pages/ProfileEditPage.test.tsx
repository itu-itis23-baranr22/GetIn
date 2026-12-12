import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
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
    await userEvent.type(screen.getByLabelText('Photo link'), 'ftp://example.com/a.png')
    await userEvent.click(screen.getByLabelText('Bio'))
    await userEvent.paste('x'.repeat(501))
    await save()

    expect(screen.getByText('Enter your display name.')).toBeInTheDocument()
    expect(screen.getByText('Enter a valid http(s) link.')).toBeInTheDocument()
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

  it('bio ve fotoğraf boşaltılırsa null gönderilir', async () => {
    const start: CurrentUser = { ...USER, bio: 'Old bio', photoUrl: 'https://example.com/a.png' }
    const { fetchMock } = await openEditor(start, {
      'PATCH /users/me': jsonResponse({ ...USER, bio: null, photoUrl: null }),
    })

    await userEvent.clear(screen.getByLabelText('Bio'))
    await userEvent.clear(screen.getByLabelText('Photo link'))
    await save()

    await screen.findByRole('heading', { name: 'Ada Lovelace' })
    expect(patchBodies(fetchMock)).toEqual([{ bio: null, photoUrl: null }])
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
