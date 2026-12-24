import { expect, test } from '@playwright/test'
import { WEB_URL } from '../playwright.config'
import { account, API, apiSession, auth, navLink, PREFIX, signIn, type Account } from './helpers'

/*
 * Yoklama ve no-show (#49, #47, US-24, US-45). Yoklama etkinlik bittikten sonra açılır; bu yüzden
 * test birkaç dakika sonra başlayan 15 dakikalık bir ilan açar ve bitmesini bekler (~20 dk).
 * Varsayılan çalıştırmada atlanır: `E2E_SLOW=1` ile açılır. Organizatörden bir ilan daha harcar.
 * İlanı arka plan görevi tamamlar: yerel yığında `local_stack.py --background-jobs` gerekir.
 *
 * Puanlama burada yok: yoklama kesinleşince, etkinlik bittikten 24 saat sonra açılır
 * (tests/backend/ratings). No-show itirazı gönderilmez; canlıda moderasyon kuyruğuna düşerdi.
 *
 * Organizatör üçüncü test hesabıdır (SMOKE_EMAIL_3), çok hesaplı akışlarda olduğu gibi.
 */

const accounts = [account(3), account(2), account(1)]
const START_IN_MS = 3 * 60_000
const DURATION_MINUTES = 15

test('R-01 US-24, US-45 etkinlik bitince yoklama alınıyor, no-show itiraz edebiliyor', async ({
  browser,
  request,
}, testInfo) => {
  test.skip(process.env.E2E_SLOW !== '1', 'uzun süren test; E2E_SLOW=1 ile çalışır')
  test.skip(testInfo.project.name !== 'desktop', 'yalnızca masaüstü projesinde')
  test.skip(accounts.some((who) => !who), 'üç test hesabı gerekli')
  test.setTimeout(START_IN_MS + DURATION_MINUTES * 60_000 + 6 * 60_000)

  const [whoA, whoB, whoC] = accounts as Account[]
  const [a, b, c] = [
    await apiSession(request, whoA),
    await apiSession(request, whoB),
    await apiSession(request, whoC),
  ]
  const start = new Date(Date.now() + START_IN_MS)
  start.setUTCSeconds(0, 0)
  const created = await request.post(`${API}/listings`, {
    headers: auth(a),
    data: {
      title: `${PREFIX} E2E web ${Date.now().toString(36)} attendance`,
      categoryId: (await (await request.get(`${API}/categories`)).json()).items[0].id,
      description: 'Automated end-to-end test listing for attendance.',
      startTime: start.toISOString(),
      durationMinutes: DURATION_MINUTES,
      location: { lat: 41.1055, lng: 29.0253, address: 'E2E attendance point' },
      capacity: 4,
      difficulty: 'beginner',
      cost: { type: 'free' },
      joinMode: 'open',
    },
  })
  if (created.status() === 429) test.skip(true, 'organizatörün günlük ilan sınırı doldu')
  expect(created.status()).toBe(201)
  const listing = await created.json()

  try {
    for (const who of [b, c]) {
      const joined = await request.post(`${API}/listings/${listing.id}/join-requests`, {
        headers: auth(who),
        data: { message: 'E2E' },
      })
      expect(joined.status()).toBe(201)
    }

    // Etkinliğin bitmesini, sonra arka plan görevinin ilanı tamamlamasını bekle (FR-33.1).
    const end = start.getTime() + DURATION_MINUTES * 60_000
    await new Promise((resolve) => setTimeout(resolve, Math.max(0, end - Date.now()) + 5_000))
    await expect
      .poll(
        async () => {
          const detail = await request.get(`${API}/listings/${listing.id}`, { headers: auth(a) })
          return (await detail.json()).status
        },
        { message: 'ilan tamamlanmadı (arka plan görevi çalışıyor mu?)', timeout: 4 * 60_000, intervals: [10_000] },
      )
      .toBe('completed')

    const context = await browser.newContext({ baseURL: WEB_URL })
    const page = await context.newPage()
    await page.goto('/login')
    await signIn(page, whoA)
    await expect(navLink(page, 'Profile')).toBeVisible()
    await page.goto(`/listings/${listing.id}`)

    await expect(page.getByText(/^Mark who came until /)).toBeVisible()
    await page
      .getByRole('group', { name: `Attendance of ${c.name}` })
      .getByRole('button', { name: 'No-show' })
      .click()
    await page.getByRole('button', { name: 'Save attendance' }).click()
    await expect(page.getByText('Attendance saved.')).toBeVisible()
    await expect(
      page.getByRole('group', { name: `Attendance of ${c.name}` }).getByRole('button', { name: 'No-show' }),
    ).toHaveAttribute('aria-pressed', 'true')
    await context.close()

    // No-show işaretlenen C itiraz formunu açar (göndermez). Yoklama 24 saat sonra kesinleşir;
    // o zamana kadar form kapalı bir düğmenin arkasındadır ama itiraz gönderilebilir (FR-57.2).
    const cContext = await browser.newContext({ baseURL: WEB_URL })
    const cPage = await cContext.newPage()
    await cPage.goto('/login')
    await signIn(cPage, whoC)
    await expect(navLink(cPage, 'Profile')).toBeVisible()
    await cPage.goto(`/listings/${listing.id}`)
    const ratings = cPage.getByRole('region', { name: 'Ratings' })
    await expect(ratings.getByText(/^Rating opens when attendance is final/)).toBeVisible()
    await ratings.getByRole('button', { name: 'Marked as a no-show by mistake?' }).click()
    await expect(ratings.getByLabel('Dispute the no-show marking')).toBeVisible()
    await expect(ratings.getByRole('button', { name: 'Send dispute' })).toBeVisible()
    await cContext.close()
  } finally {
    for (const who of [a, b, c]) {
      await request.post(`${API}/auth/logout`, { headers: auth(who) })
    }
  }
})
