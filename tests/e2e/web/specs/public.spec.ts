import { expect, test } from '@playwright/test'
import { randomEmail } from './helpers'

// Oturum gerektirmeyen senaryolar: canlı veritabanına hiçbir şey yazmaz.

test('W-01 ana sayfadan kayıt ve giriş sayfalarına gidiliyor', async ({ page }) => {
  await page.goto('/')
  await expect(page).toHaveTitle('GetIn')
  await page.getByRole('link', { name: 'Join GetIn' }).click()
  await expect(page.getByRole('heading', { name: 'Create your account' })).toBeVisible()
  await page.goto('/')
  await page.getByRole('link', { name: 'I already have an account' }).click()
  await expect(page.getByRole('heading', { name: 'Welcome back' })).toBeVisible()
})

test('W-02 US-03-S3 oturumsuz kullanıcı korumalı sayfadan girişe yönleniyor', async ({ page }) => {
  for (const path of ['/profile', '/profile/edit', '/users/00000000-0000-0000-0000-000000000000']) {
    await page.goto(path)
    await expect(page).toHaveURL(/\/login$/)
    await expect(page.getByRole('heading', { name: 'Welcome back' })).toBeVisible()
  }
})

test('W-03 US-01-S3, US-01-S4 kayıt formu eksik bilgiyi göndermeden reddediyor', async ({ page }) => {
  let registerCalls = 0
  page.on('request', (request) => {
    if (request.url().includes('/auth/register')) registerCalls++
  })
  await page.goto('/register')
  await page.getByRole('button', { name: 'Sign up' }).click()
  await expect(page.getByText('Enter your name.')).toBeVisible()
  await expect(page.getByText('Enter a valid email address.')).toBeVisible()
  await expect(page.getByText('You must be at least 18 years old to join GetIn.')).toBeVisible()
  await expect(
    page.getByText('You must accept the privacy notice to create an account.'),
  ).toBeVisible()

  await page.getByLabel('Name').fill('E2E Short Password')
  await page.getByLabel('Email').fill(randomEmail())
  await page.getByLabel('Password', { exact: true }).fill('short')
  await page.getByRole('button', { name: 'Sign up' }).click()
  await expect(page.getByText('Password must have at least 8 characters.')).toBeVisible()
  expect(registerCalls).toBe(0)
})

test('W-04 US-02-S2 yanlış bilgilerle giriş hata gösteriyor', async ({ page }) => {
  await page.goto('/login')
  await page.getByLabel('Email').fill(randomEmail())
  await page.getByLabel('Password', { exact: true }).fill('not-the-password')
  const response = page.waitForResponse((r) => r.url().includes('/auth/login'))
  await page.getByRole('button', { name: 'Sign in' }).click()
  expect((await response).status()).toBe(401)
  await expect(page.getByRole('alert')).toBeVisible()
  await expect(page).toHaveURL(/\/login$/)
})

test('W-05 US-32 şifre sıfırlama isteği adres var mı belli etmiyor', async ({ page }) => {
  await page.goto('/login')
  await page.getByRole('link', { name: 'Forgot password?' }).click()
  await expect(page.getByRole('heading', { name: 'Reset your password' })).toBeVisible()
  // Var olmayan hesap: e-posta gönderilmez, yanıt yine aynıdır.
  await page.getByLabel('Email').fill(randomEmail())
  await page.getByRole('button', { name: 'Send reset link' }).click()
  await expect(page.getByRole('status')).toContainText('If an account exists for this address')
})

test('W-06 US-32 geçersiz şifre sıfırlama linki anlaşılır hata veriyor', async ({ page }) => {
  await page.goto('/reset-password')
  await expect(page.getByRole('heading', { name: 'Link invalid' })).toBeVisible()

  await page.goto('/reset-password?token=e2e-not-a-real-token')
  await page.getByLabel('New password', { exact: true }).fill('e2e-new-password-1')
  await page.getByLabel('Repeat new password').fill('e2e-new-password-1')
  await page.getByRole('button', { name: 'Change password' }).click()
  await expect(page.getByRole('heading', { name: 'Link invalid' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Request a new link' })).toBeVisible()
})

test('W-07 gizlilik bildirimi ve bilinmeyen sayfa', async ({ page }) => {
  await page.goto('/privacy')
  await expect(page.getByRole('heading', { name: 'Privacy notice' })).toBeVisible()
  await page.goto('/this-page-does-not-exist')
  await expect(page.getByRole('heading', { name: 'Page not found' })).toBeVisible()
  await page.getByRole('link', { name: 'Back to home' }).click()
  await expect(page).toHaveURL(/\/$/)
})

test('W-08 tema değişiyor ve yenilemede korunuyor', async ({ page }) => {
  // Varsayılan tema koyu; açık temada <html> "light" sınıfını alır.
  await page.goto('/')
  const html = page.locator('html')
  const wasLight = ((await html.getAttribute('class')) ?? '').includes('light')
  const expectTheme = async (light: boolean) =>
    light ? expect(html).toHaveClass(/light/) : expect(html).not.toHaveClass(/light/)
  await page.getByRole('button', { name: /Switch to (light|dark) theme/ }).click()
  await expectTheme(!wasLight)
  await page.reload()
  await expectTheme(!wasLight)
})

test('W-09 derin bağlantı sayfa yenilenince açılıyor', async ({ page }) => {
  await page.goto('/forgot-password')
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Reset your password' })).toBeVisible()
})
