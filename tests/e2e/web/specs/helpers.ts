import { expect, type APIRequestContext, type Page } from '@playwright/test'
import { API_URL } from '../playwright.config'

export type Account = { email: string; password: string }

/** SMOKE_EMAIL / SMOKE_EMAIL_2 ... ortam değişkenlerindeki test hesabı; yoksa undefined. */
export function account(index: 1 | 2 | 3): Account | undefined {
  const suffix = index === 1 ? '' : `_${index}`
  const email = process.env[`SMOKE_EMAIL${suffix}`]
  const password = process.env[`SMOKE_PASSWORD${suffix}`]
  return email && password ? { email, password } : undefined
}

export function randomEmail(): string {
  return `e2e-${Math.random().toString(36).slice(2, 10)}@example.com`
}

/** Üst menüdeki bağlantı (sayfadaki benzer adlı bağlantılarla karışmasın). */
export function navLink(page: Page, name: string) {
  return page
    .getByRole('navigation', { name: 'Main navigation' })
    .getByRole('link', { name, exact: true })
}

/** Giriş formunu doldurur; sayfa /login'de olmalı. */
export async function signIn(page: Page, who: Account) {
  await expect(page.getByRole('heading', { name: 'Welcome back' })).toBeVisible()
  await page.getByLabel('Email').fill(who.email)
  await page.getByLabel('Password', { exact: true }).fill(who.password)
  await page.getByRole('button', { name: 'Sign in' }).click()
}

/** Üst menüdeki çıkış düğmesi (profil sayfasında ikinci bir çıkış düğmesi var). */
export async function signOut(page: Page) {
  await page
    .getByRole('navigation', { name: 'Main navigation' })
    .getByRole('button', { name: 'Sign out' })
    .click()
  await expect(navLink(page, 'Sign in')).toBeVisible()
}

/** Test hesabının API'deki kimliği ve adı (UI'da göstermeden bulmak için). */
export async function whoIs(request: APIRequestContext, who: Account) {
  const response = await request.post(`${API_URL}/api/v1/auth/login`, {
    data: { email: who.email, password: who.password },
  })
  expect(response.status()).toBe(200)
  const body = await response.json()
  await request.post(`${API_URL}/api/v1/auth/logout`, {
    headers: { Authorization: `Bearer ${body.accessToken}` },
  })
  return { id: body.user.id as string, name: body.user.displayName as string }
}
