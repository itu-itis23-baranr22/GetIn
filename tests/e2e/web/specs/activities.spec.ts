import { expect, test } from '@playwright/test'
import { API_URL } from '../playwright.config'
import {
  account,
  fillListingStart,
  futureIstanbulSlot,
  navLink,
  signIn,
  signOut,
  whoIs,
  withApiToken,
} from './helpers'

const organizer = account(1)
const participant = account(2)

// ───────── Oturum gerektirmeyen keşif ve kulüp senaryoları ─────────

test('W-15 US-16-S1, US-17-S2, US-35-S1 keşif filtreleri ve konumsuz harita görünümü', async ({
  page,
}) => {
  await page.goto('/')
  await navLink(page, 'Discover').click()
  await expect(page).toHaveURL(/\/discover/)
  await expect(page.getByRole('heading', { name: 'Find your next activity' })).toBeVisible()

  // Search dışındaki filtreler, arama kutusunun yanındaki "Filters" panelindedir.
  await page.getByRole('button', { name: /^Filters/ }).click()

  // Konum seçilmeden mesafe filtresi kapalıdır (US-17-S2).
  const distance = page.getByLabel('Distance')
  await expect(distance).toBeDisabled()

  // Boş sonuç veren arama ile haritada ilan çemberi çakışmadan nokta seçimi denenir.
  const emptyTag = `e2e-empty-${Date.now().toString(36)}`
  await page.getByLabel('Search').fill(emptyTag)
  await page.getByRole('button', { name: 'Search' }).click()
  await expect(page.getByText('No activities found')).toBeVisible()

  // Harita görünümüne geç, haritadan nokta seç -> mesafe filtresi açılır.
  await page.getByRole('button', { name: 'Map', exact: true }).click()
  await expect(page.getByText(/Public areas only:/)).toBeVisible()
  const map = page.getByRole('group', { name: 'Activities map' }).locator('.leaflet-container')
  await expect(map).toBeVisible()
  await map.click({ position: { x: 120, y: 120 } })
  await expect(page.getByText(/^Centre: /)).toBeVisible()
  await expect(distance).toBeEnabled()

  // Liste görünümüne dön ve filtreleri temizle.
  await page.getByRole('button', { name: 'List', exact: true }).click()
  await page.getByRole('button', { name: 'Clear filters' }).click()
  await expect(page.getByLabel('Search')).toHaveValue('')
})

test('W-16 FR-17 kulüpler sayfası ve olmayan ilan 404 ekranı', async ({ page }) => {
  await page.goto('/')
  await navLink(page, 'Clubs').click()
  await expect(page).toHaveURL(/\/clubs$/)
  await expect(page.getByRole('heading', { name: 'Clubs', exact: true })).toBeVisible()

  const missing = `e2e-no-club-${Date.now().toString(36)}`
  await page.getByLabel('Search clubs').fill(missing)
  await page.getByRole('button', { name: 'Search' }).click()
  await expect(page.getByText(`No clubs match “${missing}”.`)).toBeVisible()

  await page.goto('/listings/00000000-0000-0000-0000-000000000000')
  await expect(page.getByRole('heading', { name: 'Listing not found' })).toBeVisible()
})

// ───────── Test hesabı gereken Sprint 4 senaryoları ─────────

test.describe('Sprint 4 akışları (test hesabıyla)', () => {
  test.skip(!organizer, 'SMOKE_EMAIL / SMOKE_PASSWORD verilmedi')

  test('W-17 US-03-S2, US-13-S3 moderasyon erişim engeli ve doğrulanmamış kulüp başvurusu', async ({
    page,
    request,
  }) => {
    // Ön koşul: hesap moderatörse erişim engeli denenemez; öğrenci doğrulanmışsa /clubs/new atlanır.
    const me = await whoIs(request, organizer!)
    expect(me.isModerator, 'SMOKE_EMAIL hesabı moderatör olmamalı').toBe(false)

    await page.goto('/login')
    await signIn(page, organizer!)
    await expect(navLink(page, 'Profile')).toBeVisible()

    await page.goto('/moderation')
    await expect(page.getByRole('heading', { name: 'Access denied' })).toBeVisible()
    await expect(page.getByText('Only moderators can open this page.')).toBeVisible()

    if (me.verifiedStudent === null) {
      await page.goto('/clubs/new')
      await expect(page.getByRole('heading', { name: 'Verification required' })).toBeVisible()
      await page.getByRole('link', { name: 'Verify your school email' }).click()
      await expect(page).toHaveURL(/\/profile\/verify$/)
      await expect(page.getByRole('heading', { name: 'Verify your student status' })).toBeVisible()
    }

    await signOut(page)
  })

  test('W-18 US-40 kullanıcı engelleme ve profil üzerinden engeli kaldırma', async ({
    page,
    request,
  }) => {
    test.skip(!participant, 'SMOKE_EMAIL_2 / SMOKE_PASSWORD_2 verilmedi')
    const other = await whoIs(request, participant!)

    await page.goto('/login')
    await signIn(page, organizer!)
    await expect(navLink(page, 'Profile')).toBeVisible()

    try {
      await page.goto(`/users/${other.id}`)
      await expect(page.getByRole('heading', { level: 1 })).toHaveText(other.name)

      // Önceden engelliyse temiz başla.
      const existingUnblock = page.getByRole('button', { name: 'Unblock', exact: true })
      if (await existingUnblock.isVisible()) {
        await existingUnblock.click()
        await expect(page.getByRole('button', { name: `Block ${other.name}` })).toBeVisible()
      }

      await page.getByRole('button', { name: `Block ${other.name}` }).click()
      await page.getByRole('button', { name: 'Yes, block' }).click()
      await expect(page.getByText(`You blocked ${other.name}.`)).toBeVisible()

      // Kendi profilimdeki engellenenler listesinde görünür ve buradan kaldırılır.
      await navLink(page, 'Profile').click()
      await expect(page).toHaveURL(/\/profile$/)
      await page.getByRole('button', { name: 'Blocked users' }).click()
      const section = page.getByRole('region', { name: 'Blocked users' })
      await expect(section.getByRole('link', { name: other.name })).toBeVisible()
      await section.getByRole('button', { name: `Unblock ${other.name}` }).click()
      await expect(section.getByRole('link', { name: other.name })).not.toBeVisible()
    } finally {
      await withApiToken(request, organizer!, async (headers) => {
        const unblock = await request.delete(`${API_URL}/api/v1/users/${other.id}/block`, { headers })
        expect.soft(unblock.status(), 'temizlik: engel kaldırılamadı').toBe(204)
      })
    }

    await signOut(page)
  })

  test('W-19 US-09..US-12, US-16, US-18, US-19, US-22, US-23, US-29, US-35, US-37 ilan yaşam döngüsü', async ({
    browser,
    page,
    request,
  }, testInfo) => {
    test.skip(!participant, 'SMOKE_EMAIL_2 / SMOKE_PASSWORD_2 verilmedi')
    // Günlük 5 ilan sınırı: bu yolculuk proje başına yalnızca 1 ilan açar ve sonunda iptal eder.
    test.setTimeout(90_000)

    const other = await whoIs(request, participant!)
    const tag = `${testInfo.project.name}-${Date.now().toString(36)}`
    const initialTitle = `[smoke] Campus walk ${tag}`
    const updatedTitle = `${initialTitle} edited`
    const meetingAddress = `ITU Ayazaga Gate ${tag}`
    const boardMessage = `See you at the gate (${tag})`
    const slot = futureIstanbulSlot(30)

    let listingId: string | null = null
    let cancelledInUi = false

    const participantContext = await browser.newContext({
      baseURL: testInfo.project.use.baseURL,
      viewport: testInfo.project.use.viewport,
      isMobile: testInfo.project.use.isMobile,
      hasTouch: testInfo.project.use.hasTouch,
    })
    const participantPage = await participantContext.newPage()

    try {
      // 1. Organizatör giriş yapar ve ilan oluşturur (US-09-S1).
      await page.goto('/login')
      await signIn(page, organizer!)
      await expect(navLink(page, 'Create listing')).toBeVisible()
      await navLink(page, 'Create listing').click()
      await expect(page.getByRole('heading', { name: 'Create a listing' })).toBeVisible()

      // Kategoriler yüklenene kadar bekle.
      const categorySelect = page.getByLabel('Category')
      await expect(categorySelect.locator('option')).not.toHaveCount(1)
      const firstCategoryValue = await categorySelect.locator('option').nth(1).getAttribute('value')
      expect(firstCategoryValue).toBeTruthy()

      await page.getByLabel('Title', { exact: true }).fill(initialTitle)
      await categorySelect.selectOption(firstCategoryValue!)
      await page
        .getByLabel('Description', { exact: true })
        .fill('Afternoon campus walk around Ayazaga with fellow students.')
      await fillListingStart(page, slot.date, slot.time)

      // Leaflet haritasından buluşma noktası seç.
      const map = page.getByRole('group', { name: 'Meeting point map' }).locator('.leaflet-container')
      await expect(map).toBeVisible()
      await map.click({ position: { x: 140, y: 140 } })
      await expect(page.getByText(/^Selected: /)).toBeVisible()
      await page.getByLabel('Meeting point description').fill(meetingAddress)

      const createResponsePromise = page.waitForResponse(
        (res) => res.url().endsWith('/api/v1/listings') && res.request().method() === 'POST',
      )
      await page.getByRole('button', { name: 'Publish listing' }).click()
      const createResponse = await createResponsePromise
      // Yalnızca günlük ilan sınırı atlama nedenidir; başka bir 429 (ör. istek sınırı) hatadır.
      // Tekrar denemede atlanmaz: ilk denemenin hatası "flaky" sayılıp gizlenirdi.
      if (createResponse.status() === 429 && testInfo.retry === 0) {
        const { code } = await createResponse.json()
        test.skip(code === 'DAILY_LIMIT_REACHED', 'Organizatör hesabının günlük 5 ilan sınırı doldu')
      }
      expect(createResponse.status()).toBe(201)
      const created = await createResponse.json()
      listingId = created.id as string

      await expect(page).toHaveURL(new RegExp(`/listings/${listingId}$`))
      await expect(page.getByText('Your listing is published.')).toBeVisible()
      await expect(page.getByText(meetingAddress)).toBeVisible()
      await expect(page.getByRole('region', { name: 'Message board' })).toBeVisible()

      // 2. Keşif sayfasında anahtar kelimeyle bulunur ve tam adres sızmaz (US-16-S1, US-35-S1, US-12-S1).
      await navLink(page, 'Discover').click()
      await page.getByLabel('Search').fill(tag)
      await page.getByRole('button', { name: 'Search' }).click()
      const card = page.getByRole('link', { name: initialTitle })
      await expect(card).toBeVisible()
      await expect(page.locator('body')).not.toContainText(meetingAddress)

      // 3. Katılımcı oturum açar, tam konumu göremez, katılma isteği gönderir (US-12-S1, US-18-S1).
      await participantPage.goto('/login')
      await signIn(participantPage, participant!)
      await expect(navLink(participantPage, 'Profile')).toBeVisible()

      await participantPage.goto(`/listings/${listingId}`)
      await expect(participantPage.getByRole('heading', { name: initialTitle })).toBeVisible()
      await expect(
        participantPage.getByText('The exact meeting point is shared with approved participants.'),
      ).toBeVisible()
      await expect(participantPage.locator('body')).not.toContainText(meetingAddress)
      await expect(participantPage.getByRole('region', { name: 'Message board' })).not.toBeVisible()
      // Şikayet düğmesi görünür (US-29); canlı kuyruğa yazmamak için gönderilmez.
      await expect(participantPage.getByRole('button', { name: 'Report listing' })).toBeVisible()

      await participantPage.getByLabel('Message to the organizer (optional)').fill('Joining from E2E!')
      await participantPage.getByRole('button', { name: 'Request to join' }).click()
      await expect(
        participantPage.getByText('Your request is waiting for the organizer’s decision.'),
      ).toBeVisible()

      // "My activities" sayfasında, yaklaşan etkinlikler arasında bekleyen istek olarak görünür.
      // Menüdeki "My requests" ve "My listings" #178 ile kalktı (PO kararı, #166).
      await navLink(participantPage, 'My activities').click()
      await expect(participantPage).toHaveURL(/\/my-activities(\?|$)/)
      const requestCard = participantPage
        .getByRole('region', { name: 'Upcoming' })
        .getByRole('article', { name: initialTitle, exact: true })
      await expect(requestCard).toBeVisible()
      await expect(requestCard.getByText('Waiting for approval', { exact: true })).toBeVisible()

      // Onaylanmadan pano engellenir (US-23-S2).
      await participantPage.goto(`/listings/${listingId}/board`)
      await expect(
        participantPage.getByText('Only the organizer and approved participants can see the message board.'),
      ).toBeVisible()

      // 4. Organizatör bildirimden ilana gider ve katılımcıyı onaylar (US-22, US-19-S1).
      await page.goto('/notifications')
      const reqNotice = page.locator('li', { hasText: initialTitle }).first()
      await expect(reqNotice).toBeVisible()
      await reqNotice.getByRole('link', { name: 'View listing' }).click()
      await expect(page).toHaveURL(new RegExp(`/listings/${listingId}$`))

      await page.getByRole('button', { name: `Approve ${other.name}` }).click()
      await expect(page.getByText(`${other.name} is approved.`)).toBeVisible()

      // 5. Onaylanan katılımcı tam konumu ve mesaj panosunu görür, mesaj atıp siler (US-12-S2, US-23-S1, US-37-S1).
      await participantPage.goto('/notifications')
      const approvedNotice = participantPage.locator('li', { hasText: initialTitle }).first()
      await expect(approvedNotice).toBeVisible()
      await approvedNotice.getByRole('link', { name: 'View listing' }).click()
      await expect(participantPage).toHaveURL(new RegExp(`/listings/${listingId}$`))
      await expect(participantPage.getByText('✓ You are going to this activity.')).toBeVisible()
      await expect(participantPage.getByText(meetingAddress)).toBeVisible()

      // Pano ilan detay sayfasına gömülüdür.
      await expect(participantPage.getByRole('region', { name: 'Message board' })).toBeVisible()
      await participantPage.getByLabel('Write a message').fill(boardMessage)
      await participantPage.getByRole('button', { name: 'Send' }).click()
      await expect(participantPage.getByText(boardMessage)).toBeVisible()

      // Organizatör mesajı ve mesaj şikayet düğmesini görür (US-23-S1, US-29).
      // Açık pano yeni mesajı en geç 10 saniyede getirir (FR-31).
      await expect(page.getByText(boardMessage)).toBeVisible()
      const msgRow = page.locator('li', { hasText: boardMessage })
      await expect(msgRow.getByRole('button', { name: 'Report' })).toBeVisible()

      // Katılımcı kendi mesajını siler (US-37-S1).
      await participantPage.getByRole('button', { name: 'Delete your message' }).click()
      await expect(participantPage.getByText(boardMessage)).not.toBeVisible()

      // 6. Organizatör ilanı düzenler ve iptal eder (US-10-S1, US-11-S1).
      await page.getByRole('link', { name: 'Edit listing' }).click()
      await expect(page.getByRole('heading', { name: 'Edit listing' })).toBeVisible()
      await page.getByLabel('Title').fill(updatedTitle)
      await page.getByRole('button', { name: 'Save changes' }).click()
      await expect(page).toHaveURL(new RegExp(`/listings/${listingId}$`))
      await expect(page.getByRole('heading', { name: updatedTitle })).toBeVisible()

      await page.getByRole('button', { name: 'Cancel listing' }).click()
      await page.getByLabel('Reason (optional)').fill('Web E2E cleanup')
      await page.getByRole('button', { name: 'Confirm cancellation' }).click()
      await expect(page.getByText(/Listing cancelled\./)).toBeVisible()
      cancelledInUi = true
      await expect(page.getByRole('region', { name: 'Message board' })).not.toBeVisible()

      // Katılımcıya iptal bildirimi gider ve tümünü okundu işaretler (US-11-S1, FR-27).
      await participantPage.goto('/notifications')
      await expect(participantPage.locator('li', { hasText: updatedTitle }).first()).toBeVisible()
      const markAll = participantPage.getByRole('button', { name: 'Mark all as read' })
      if (await markAll.isEnabled()) {
        await markAll.click()
        await expect(participantPage.getByText('You are all caught up.')).toBeVisible()
      }

      await signOut(participantPage)
      await signOut(page)
    } finally {
      await participantContext.close()
      if (listingId && !cancelledInUi) {
        await withApiToken(request, organizer!, async (headers) => {
          const cancel = await request.post(`${API_URL}/api/v1/listings/${listingId}/cancel`, {
            headers,
            data: { reason: 'E2E cleanup' },
          })
          expect.soft(cancel.status(), `temizlik: ${listingId} iptal edilemedi`).toBe(200)
        })
      }
    }
  })
})
