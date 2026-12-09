import { expect, test } from '@playwright/test'
import { account, navLink, signIn, signOut, whoIs } from './helpers'

// Test hesabı gereken senaryolar (SMOKE_EMAIL / SMOKE_PASSWORD). Hesap yoksa atlanır.
const organizer = account(1)
const participant = account(2)

test.describe('test hesabıyla', () => {
  test.skip(!organizer, 'SMOKE_EMAIL / SMOKE_PASSWORD verilmedi')

  test('W-10 US-02-S1, US-02-S6 giriş, profil ve çıkış', async ({ page, request }) => {
    const me = await whoIs(request, organizer!)
    await page.goto('/profile')
    await expect(page).toHaveURL(/\/login$/)
    await signIn(page, organizer!)
    // Giriş sonrası kullanıcı istediği sayfaya döner.
    await expect(page).toHaveURL(/\/profile$/)
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(me.name)
    await expect(navLink(page, 'Profile')).toBeVisible()

    await signOut(page)
    await page.goto('/profile')
    await expect(page).toHaveURL(/\/login$/)
  })

  test('W-11 US-02-S4 e-posta büyük harfle yazılsa da giriş yapılıyor', async ({ page }) => {
    await page.goto('/login')
    await signIn(page, { ...organizer!, email: organizer!.email.toUpperCase() })
    await expect(navLink(page, 'Profile')).toBeVisible()
    await signOut(page)
  })

  test('W-12 US-04-S2 profil düzenleniyor', async ({ page }) => {
    await page.goto('/login')
    await signIn(page, organizer!)
    await expect(navLink(page, 'Profile')).toBeVisible()
    await page.goto('/profile/edit')
    const bio = page.getByLabel('Bio')
    const original = await bio.inputValue()
    const changed = `E2E bio ${Date.now()}`
    try {
      await bio.fill(changed)
      await page.getByRole('button', { name: 'Save changes' }).click()
      await expect(page).toHaveURL(/\/profile$/)
      await expect(page.getByText(changed)).toBeVisible()
    } finally {
      await page.goto('/profile/edit')
      await page.getByLabel('Bio').fill(original)
      await page.getByRole('button', { name: 'Save changes' }).click()
      await expect(page).toHaveURL(/\/profile$/)
    }
    await signOut(page)
  })

  test('W-13 US-05-S1 başkasının herkese açık profili e-posta göstermiyor', async ({
    page,
    request,
  }) => {
    test.skip(!participant, 'SMOKE_EMAIL_2 / SMOKE_PASSWORD_2 verilmedi')
    const other = await whoIs(request, participant!)
    await page.goto('/login')
    await signIn(page, organizer!)
    await expect(navLink(page, 'Profile')).toBeVisible()
    await page.goto(`/users/${other.id}`)
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(other.name)
    await expect(page.getByText('Trust')).toBeVisible()
    await expect(page.locator('body')).not.toContainText(participant!.email)
    await signOut(page)
  })

  test('W-14 bilinmeyen kullanıcının profili anlaşılır mesaj veriyor', async ({ page }) => {
    await page.goto('/login')
    await signIn(page, organizer!)
    await expect(navLink(page, 'Profile')).toBeVisible()
    await page.goto('/users/00000000-0000-0000-0000-000000000000')
    await expect(page.getByRole('heading', { name: 'User not found' })).toBeVisible()
    await signOut(page)
  })
})
