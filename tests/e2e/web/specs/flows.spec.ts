import { expect, test, type Browser, type BrowserContext, type Page } from '@playwright/test'
import { WEB_URL } from '../playwright.config'
import {
  account,
  API,
  apiSession,
  auth,
  istanbulDate,
  navLink,
  PREFIX,
  randomEmail,
  signIn,
  type Account,
  type Session,
} from './helpers'

/*
 * Çok hesaplı akışlar (#54): ilan, katılım, bekleme listesi, mesaj panosu, bildirimler,
 * engelleme ve hesap silme. Her hesap kendi tarayıcı oturumunda (context) açık kalır, böylece
 * çıkış yapıp yeniden girmeden A (organizatör), B ve C (katılımcılar) arasında geçilir.
 *
 * Testler sırayla birbirinin bıraktığı durumdan devam eder (serial): biri düşerse sonrakiler
 * atlanır. Organizatör iki ilan harcar (günlük sınır 5); ilanlar sonunda iptal edilir.
 * Yalnızca masaüstü projesinde çalışır; telefon projesi aynı ilanları ikinci kez açmasın.
 *
 * Organizatör (A) üçüncü test hesabıdır (SMOKE_EMAIL_3): birinci hesap smoke, API ve W-19 ile
 * günlük 5 ilanını zaten harcıyor.
 */

const accounts = [account(3), account(2), account(1)]

type Actor = { who: Account; session: Session; context: BrowserContext; page: Page }

async function signedIn(browser: Browser, who: Account, session: Session): Promise<Actor> {
  const context = await browser.newContext({ baseURL: WEB_URL })
  const page = await context.newPage()
  await page.goto('/login')
  await signIn(page, who)
  await expect(navLink(page, 'Profile')).toBeVisible()
  return { who, session, context, page }
}

type FormValues = {
  title: string
  date: string
  time: string
  duration: string
  capacity: string
  joinMode: 'I approve each request' | 'Anyone can join right away'
}

async function fillListingForm(page: Page, values: FormValues) {
  await expect(page.getByRole('heading', { name: 'Create a listing' })).toBeVisible()
  await page.getByLabel('Title', { exact: true }).fill(values.title)
  await page.getByLabel('Category', { exact: true }).selectOption({ index: 1 })
  await page
    .getByLabel('Description', { exact: true })
    .fill('Automated end-to-end test listing. It is cancelled after the test.')
  await page.getByLabel('Date', { exact: true }).fill(values.date)
  await page.getByLabel('Start time (Istanbul)').fill(values.time)
  await page.getByLabel('Duration (minutes)').fill(values.duration)
  await page.getByLabel('Capacity', { exact: true }).fill(values.capacity)
  await page.getByLabel(values.joinMode).check()
  await page.getByLabel('Free', { exact: true }).check()
  // Haritanın ortasına tıklanır (açılışta İstanbul ortada).
  await page.getByRole('group', { name: 'Meeting point map' }).click()
  await expect(page.getByText(/^Selected: /)).toBeVisible()
  await page.getByLabel('Meeting point description').fill('E2E test meeting point')
}

/** Bildirimler sayfasında bu ilanın, verilen başlıklı bildirimi. */
function notification(page: Page, title: string, listingTitle: string) {
  return page.getByRole('listitem').filter({ hasText: title }).filter({ hasText: listingTitle })
}

const LISTING_URL = /\/listings\/[0-9a-f-]{36}$/

test.describe.serial('çok hesaplı akışlar', () => {
  test.skip(
    accounts.some((who) => !who),
    'SMOKE_EMAIL, SMOKE_EMAIL_2, SMOKE_EMAIL_3 ve şifreleri verilmedi',
  )

  const tag = Date.now().toString(36)
  const approvalTitle = `${PREFIX} E2E web ${tag} approval`
  const openTitle = `${PREFIX} E2E web ${tag} open`
  let a: Actor
  let b: Actor
  let c: Actor
  let approvalUrl = ''
  let openUrl = ''
  const createdIds: string[] = []

  test.beforeAll(async ({ browser, request }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'yalnızca masaüstü projesinde')
    const [whoA, whoB, whoC] = accounts as Account[]
    const sessions = [
      await apiSession(request, whoA),
      await apiSession(request, whoB),
      await apiSession(request, whoC),
    ]
    a = await signedIn(browser, whoA, sessions[0])
    b = await signedIn(browser, whoB, sessions[1])
    c = await signedIn(browser, whoC, sessions[2])
  })

  test.afterAll(async ({ request }) => {
    if (!a) return
    // Yarıda kalan bir çalıştırma da ilan ve engel bırakmasın.
    for (const id of createdIds) {
      await request.post(`${API}/listings/${id}/cancel`, { headers: auth(a.session), data: {} })
    }
    if (b && c) await request.delete(`${API}/users/${c.session.id}/block`, { headers: auth(b.session) })
    for (const actor of [a, b, c]) {
      if (!actor) continue
      await request.post(`${API}/auth/logout`, { headers: auth(actor.session) })
      await actor.context.close()
    }
  })

  test('F-01 US-09-S2…S4 hatalı ilan formu yayımlanmıyor', async () => {
    const page = a.page
    const valid: FormValues = {
      title: `${PREFIX} E2E web ${tag} invalid`,
      date: istanbulDate(3),
      time: '10:00',
      duration: '60',
      capacity: '4',
      joinMode: 'I approve each request',
    }
    const cases: [Partial<FormValues>, string][] = [
      [{ date: istanbulDate(-1) }, 'Date'],
      [{ capacity: '1' }, 'Capacity'],
      [{ duration: '10' }, 'Duration (minutes)'],
    ]
    for (const [override, field] of cases) {
      await page.goto('/listings/new')
      await fillListingForm(page, { ...valid, ...override })
      await page.getByRole('button', { name: 'Publish listing' }).click()
      await expect(page.getByLabel(field, { exact: true })).toHaveAttribute('aria-invalid', 'true')
      await expect(page).toHaveURL(/\/listings\/new$/)
    }
  })

  test('F-02 US-09-S1, US-12 haritadan konumla onaylı ilan açılıyor; tam konum gizli', async ({
    browser,
  }) => {
    const page = a.page
    await page.goto('/listings/new')
    await fillListingForm(page, {
      title: approvalTitle,
      date: istanbulDate(3),
      time: '10:00',
      duration: '120',
      capacity: '4',
      joinMode: 'I approve each request',
    })
    await page.getByRole('button', { name: 'Publish listing' }).click()
    await page.waitForURL(LISTING_URL, { timeout: 30_000 }).catch(async () => {
      const alerts = (await page.getByRole('alert').allInnerTexts()).join(' | ')
      test.skip(/limit/i.test(alerts), 'organizatörün günlük ilan sınırı doldu')
      throw new Error(`ilan yayımlanmadı: ${alerts}`)
    })
    approvalUrl = new URL(page.url()).pathname
    createdIds.push(approvalUrl.split('/').pop()!)
    await expect(page.getByText('Your listing is published.')).toBeVisible()
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(approvalTitle)
    await expect(page.getByText('The organizer approves requests')).toBeVisible()
    await expect(page.getByText('E2E test meeting point')).toBeVisible()

    // Oturumsuz ziyaretçi ilanı görür ama tam buluşma noktasını görmez (US-12-S1).
    const guest = await browser.newContext({ baseURL: WEB_URL })
    const guestPage = await guest.newPage()
    await guestPage.goto(approvalUrl)
    await expect(guestPage.getByRole('heading', { level: 1 })).toHaveText(approvalTitle)
    await expect(
      guestPage.getByText('The exact meeting point is shared with approved participants.'),
    ).toBeVisible()
    await expect(guestPage.getByText('E2E test meeting point')).toHaveCount(0)
    await expect(guestPage.getByRole('link', { name: 'Sign in to join' })).toBeVisible()
    await guest.close()
  })

  test('F-03 US-18-S1, US-19-S1, US-12-S2 istek gönderiliyor, onaylanınca tam konum açılıyor', async () => {
    test.skip(!approvalUrl, 'F-02 ilan açamadı')
    await b.page.goto(approvalUrl)
    await expect(b.page.getByText('The organizer approves each request.')).toBeVisible()
    await b.page.getByRole('button', { name: 'Request to join' }).click()
    await expect(b.page.getByText(/Your request is waiting for the organizer/)).toBeVisible()

    await b.page.goto('/my-requests')
    await expect(b.page.getByText(approvalTitle)).toBeVisible()

    // Organizatör kendi ilanında katılma düğmesi görmez (US-18-S3).
    await a.page.goto(approvalUrl)
    await expect(a.page.getByRole('button', { name: 'Request to join' })).toHaveCount(0)
    await a.page.getByRole('button', { name: `Approve ${b.session.name}` }).click()
    await expect(a.page.getByText(`${b.session.name} is approved.`)).toBeVisible()
    await expect(a.page.getByText('No pending requests.')).toBeVisible()

    await b.page.goto(approvalUrl)
    await expect(b.page.getByText('✓ You are going to this activity.')).toBeVisible()
    await expect(b.page.getByText('E2E test meeting point')).toBeVisible()
    await expect(b.page.getByRole('link', { name: 'Open on the map' })).toBeVisible()
  })

  test('F-04 US-19-S2, US-18-S6 reddedilen kullanıcı tekrar istek gönderemiyor', async () => {
    test.skip(!approvalUrl, 'F-02 ilan açamadı')
    await c.page.goto(approvalUrl)
    await c.page.getByRole('button', { name: 'Request to join' }).click()
    await expect(c.page.getByText(/Your request is waiting for the organizer/)).toBeVisible()

    await a.page.goto(approvalUrl)
    await a.page.getByRole('button', { name: `Decline ${c.session.name}` }).click()
    await expect(a.page.getByText(`${c.session.name}'s request was declined.`)).toBeVisible()

    await c.page.goto(approvalUrl)
    await expect(
      c.page.getByText('The organizer declined your request for this activity.'),
    ).toBeVisible()
    await expect(c.page.getByRole('button', { name: 'Request to join' })).toHaveCount(0)
    await expect(c.page.getByText('E2E test meeting point')).toHaveCount(0)
  })

  test('F-05 US-10-S1 organizatör saati değiştiriyor', async () => {
    test.skip(!approvalUrl, 'F-02 ilan açamadı')
    await a.page.goto(`${approvalUrl}/edit`)
    await a.page.getByLabel('Start time (Istanbul)').fill('11:00')
    await a.page.getByRole('button', { name: 'Save changes' }).click()
    await expect(a.page).toHaveURL(LISTING_URL)
    await expect(a.page.getByText(/11:00/).first()).toBeVisible()
  })

  test('F-06 US-23, US-37 mesaj panosu: yazma, silme, erişim', async () => {
    test.skip(!approvalUrl, 'F-02 ilan açamadı')
    const first = `E2E hello ${tag}`
    const second = `E2E to be deleted ${tag}`
    const board = b.page.getByRole('region', { name: 'Message board' })

    await b.page.goto(approvalUrl)
    for (const text of [first, second]) {
      await board.getByPlaceholder('Write a message…').fill(text)
      await board.getByRole('button', { name: 'Send' }).click()
      await expect(board.getByRole('log', { name: 'Messages' })).toContainText(text)
    }
    await board
      .getByRole('listitem')
      .filter({ hasText: second })
      .getByRole('button', { name: 'Delete your message' })
      .click()
    await expect(board.getByText(second)).toHaveCount(0)
    await expect(board.getByText(first)).toBeVisible()

    // Reddedilen kullanıcı panoyu ne ilan sayfasında ne doğrudan adresinde görür (US-23-S2).
    await c.page.goto(approvalUrl)
    await expect(c.page.getByRole('heading', { level: 1 })).toHaveText(approvalTitle)
    await expect(c.page.getByRole('region', { name: 'Message board' })).toHaveCount(0)
    await c.page.goto(`${approvalUrl}/board`)
    await expect(
      c.page.getByText('Only the organizer and approved participants can see the message board.'),
    ).toBeVisible()
    await expect(c.page.getByText(first)).toHaveCount(0)

    // Organizatör başkasının mesajını silebilir (US-37-S2).
    await a.page.goto(approvalUrl)
    const aBoard = a.page.getByRole('region', { name: 'Message board' })
    await expect(aBoard.getByText(first)).toBeVisible()
    await aBoard.getByRole('button', { name: `Delete message from ${b.session.name}` }).first().click()
    await expect(aBoard.getByText(first)).toHaveCount(0)
  })

  test('F-07 US-36, US-20, US-21, US-19-S5 açık ilan, bekleme listesi, yer teklifi, çıkarma', async ({
    request,
  }) => {
    const start = new Date(Date.now() + 4 * 86_400_000)
    start.setUTCSeconds(0, 0)
    const response = await request.post(`${API}/listings`, {
      headers: auth(a.session),
      data: {
        title: openTitle,
        categoryId: (await (await request.get(`${API}/categories`)).json()).items[0].id,
        description: 'Automated end-to-end test listing. It is cancelled after the test.',
        startTime: start.toISOString(),
        durationMinutes: 60,
        location: { lat: 41.1055, lng: 29.0253, address: 'E2E open meeting point' },
        capacity: 2,
        difficulty: 'beginner',
        cost: { type: 'free' },
        joinMode: 'open',
      },
    })
    if (response.status() === 429) test.skip(true, 'organizatörün günlük ilan sınırı doldu')
    expect(response.status()).toBe(201)
    const listing = await response.json()
    createdIds.push(listing.id)
    openUrl = `/listings/${listing.id}`

    // Kapasite 2 = organizatör + 1 kişi. B hemen katılır (US-36-S2).
    await b.page.goto(openUrl)
    await expect(b.page.getByText('Join right away', { exact: true })).toBeVisible()
    await b.page.getByRole('button', { name: 'Join', exact: true }).click()
    await expect(b.page.getByText('✓ You are going to this activity.')).toBeVisible()

    // Dolu ilanda C bekleme listesine girer (US-36-S3, US-20-S1).
    await c.page.goto(openUrl)
    await expect(c.page.getByText('This activity is full. You can join the waitlist.')).toBeVisible()
    await c.page.getByRole('button', { name: 'Join the waitlist' }).click()
    await expect(c.page.getByText(/^You are (#1 )?on the waitlist\.$/)).toBeVisible()

    // B ayrılır; etkinliğe 24 saatten fazla var, son dakika iptali sayılmaz (US-21-S1).
    await b.page.goto(openUrl)
    await b.page.getByRole('button', { name: 'Leave activity' }).click()
    await b.page.getByRole('button', { name: 'Yes, leave' }).click()
    await expect(b.page.getByText('You left the activity.', { exact: true })).toBeVisible()
    await expect(b.page.getByText('E2E open meeting point')).toHaveCount(0)

    // Boşalan yer C'ye teklif edilir, C kabul eder (US-20-S2).
    await c.page.goto(openUrl)
    await expect(c.page.getByText('A place is free for you.')).toBeVisible()
    await c.page.getByRole('button', { name: "I'm joining" }).click()
    await expect(c.page.getByText("You're in! The exact meeting point is now shown below.")).toBeVisible()
    await expect(c.page.getByText('E2E open meeting point')).toBeVisible()

    // Organizatör C'nin bekleme listesinden geldiğini görür ve onu çıkarır (US-19-S5).
    await a.page.goto(openUrl)
    const panel = a.page.getByRole('region', { name: 'Participants and requests' })
    await expect(panel.getByText('· from the waitlist')).toBeVisible()
    await panel.getByRole('button', { name: `Remove ${c.session.name}` }).click()
    await panel.getByRole('button', { name: 'Yes, remove' }).click()
    await expect(a.page.getByText(`${c.session.name} was removed.`)).toBeVisible()
    await expect(panel.getByText('Nobody has joined yet.')).toBeVisible()

    await c.page.goto(openUrl)
    await expect(c.page.getByText('The organizer removed you from this activity.')).toBeVisible()
  })

  test('F-08 FR-27, NFR-10.2 bildirimler İngilizce geliyor, okundu işaretleniyor', async () => {
    test.skip(!approvalUrl || !openUrl, 'F-02 ya da F-07 ilan açamadı')
    const expected: [Actor, string, string][] = [
      [a, 'New join request', approvalTitle],
      [a, 'New participant', openTitle],
      [a, 'A participant left', openTitle],
      [b, 'Request approved', approvalTitle],
      [b, 'Activity changed', approvalTitle],
      [c, 'Request declined', approvalTitle],
      [c, 'A place opened up for you', openTitle],
      [c, 'Removed from the activity', openTitle],
    ]
    for (const [actor, title, listingTitle] of expected) {
      await actor.page.goto('/notifications')
      await expect(
        notification(actor.page, title, listingTitle).first(),
        `${actor.session.name}: "${title}" bildirimi (${listingTitle})`,
      ).toBeVisible()
    }

    // Tek bildirim okundu işaretlenir.
    await c.page.goto('/notifications')
    const item = notification(c.page, 'Removed from the activity', openTitle).first()
    await item.getByRole('button', { name: /^Mark “.+” as read$/ }).click()
    await expect(item.getByText('(unread)')).toHaveCount(0)

    // Hepsi okundu işaretlenir; okunmamış filtresi boş kalır.
    await a.page.goto('/notifications')
    await a.page.getByRole('button', { name: 'Mark all as read' }).click()
    await expect(a.page.getByText('You are all caught up.')).toBeVisible()
    await a.page.getByRole('group', { name: 'Filter' }).getByRole('button', { name: 'Unread' }).click()
    await expect(a.page.getByText('No unread notifications.')).toBeVisible()

    // Bildirimden ilana gidilir.
    await b.page.goto('/notifications')
    await notification(b.page, 'Request approved', approvalTitle)
      .first()
      .getByRole('link', { name: 'View listing' })
      .click()
    await expect(b.page).toHaveURL(new RegExp(`${approvalUrl}$`))
  })

  test('F-09 US-39 engelleme ve engeli kaldırma', async () => {
    await b.page.goto(`/users/${c.session.id}`)
    await expect(b.page.getByRole('heading', { level: 1 })).toHaveText(c.session.name)
    await expect(b.page.locator('body')).not.toContainText(c.who.email)
    await b.page.getByRole('button', { name: `Block ${c.session.name}` }).click()
    await b.page.getByRole('button', { name: 'Yes, block' }).click()
    await expect(b.page.getByText(`You blocked ${c.session.name}.`)).toBeVisible()

    await b.page.goto('/profile')
    await b.page.getByRole('button', { name: 'Blocked users' }).click()
    const list = b.page.getByRole('region', { name: 'Blocked users' })
    await expect(list.getByText(c.session.name)).toBeVisible()
    await list.getByRole('button', { name: `Unblock ${c.session.name}` }).click()
    await expect(list.getByText('You have not blocked anyone.')).toBeVisible()
  })

  test('F-10 US-06 hesap silinince panodaki mesaj "Deleted user" olarak kalıyor', async ({
    browser,
    request,
  }) => {
    test.skip(!approvalUrl, 'F-02 ilan açamadı')
    const temp: Account = { email: randomEmail(), password: `E2e-${tag}-password` }
    const context = await browser.newContext({ baseURL: WEB_URL })
    const page = await context.newPage()
    try {
      await page.goto('/register')
      await page.getByLabel('Name', { exact: true }).fill(`E2E Temp ${tag}`)
      await page.getByLabel('Email', { exact: true }).fill(temp.email)
      await page.getByLabel('Password', { exact: true }).fill(temp.password)
      await page.getByLabel('I am at least 18 years old').check()
      await page.getByLabel(/I have read and accept the/).check()
      await page.getByRole('button', { name: 'Sign up' }).click()
      await expect(navLink(page, 'Profile')).toBeVisible()

      await page.goto(approvalUrl)
      await page.getByRole('button', { name: 'Request to join' }).click()
      await expect(page.getByText(/Your request is waiting for the organizer/)).toBeVisible()
      // Onay F-03'te arayüzden denendi; burada API'den.
      const requests = await request.get(`${API}${approvalUrl}/join-requests?pageSize=100`, {
        headers: auth(a.session),
      })
      const pending = (await requests.json()).items.find(
        (item: { status: string; applicant: { displayName: string } }) =>
          item.status === 'pending' && item.applicant.displayName === `E2E Temp ${tag}`,
      )
      expect(pending, 'geçici hesabın isteği').toBeTruthy()
      const approved = await request.post(`${API}/join-requests/${pending.id}/approve`, {
        headers: auth(a.session),
        data: {},
      })
      expect(approved.status()).toBe(200)

      const message = `E2E from temp ${tag}`
      await page.goto(approvalUrl)
      const board = page.getByRole('region', { name: 'Message board' })
      await board.getByPlaceholder('Write a message…').fill(message)
      await board.getByRole('button', { name: 'Send' }).click()
      await expect(board.getByRole('log', { name: 'Messages' })).toContainText(message)

      await page.goto('/profile')
      await page.getByRole('button', { name: 'Delete account' }).click()
      const section = page.getByRole('region', { name: 'Delete account' })
      await expect(section.getByText('This is permanent and cannot be undone.')).toBeVisible()
      await section.getByRole('button', { name: 'Delete my account' }).click()
      await expect(section.getByText('Enter your password.')).toBeVisible()
      await section.getByLabel('Enter your password to confirm').fill(temp.password)
      await section.getByRole('button', { name: 'Delete my account' }).click()
      await expect(page.getByText('Your account has been deleted.')).toBeVisible()
      await expect(navLink(page, 'Sign in')).toBeVisible()

      const login = await request.post(`${API}/auth/login`, { data: temp })
      expect(login.status()).toBe(401)

      await a.page.goto(approvalUrl)
      const item = a.page
        .getByRole('region', { name: 'Message board' })
        .getByRole('listitem')
        .filter({ hasText: message })
      await expect(item).toContainText('Deleted user')
    } finally {
      await context.close()
    }
  })

  test('F-11 US-11-S1 organizatör ilanı iptal ediyor, katılımcıya bildiriliyor', async () => {
    test.skip(!approvalUrl, 'F-02 ilan açamadı')
    await a.page.goto(approvalUrl)
    await a.page.getByRole('button', { name: 'Cancel listing' }).click()
    await expect(
      a.page.getByText('Participants and people on the waitlist will be notified.'),
    ).toBeVisible()
    await a.page.getByRole('button', { name: 'Confirm cancellation' }).click()
    await expect(a.page.getByText(/^Listing cancelled\. \d+ (person was|people were) notified\./)).toBeVisible()
    await expect(a.page.getByRole('button', { name: 'Edit listing' })).toHaveCount(0)

    await b.page.goto('/notifications')
    await expect(notification(b.page, 'Activity cancelled', approvalTitle).first()).toBeVisible()
  })
})
