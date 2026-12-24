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
const menuReady = new WeakSet<Page>()
export function openMenuOnPhone(page: Page) {
  if (menuReady.has(page)) return
  menuReady.add(page)
  void page.addLocatorHandler(
    page.getByRole('button', { name: 'Open navigation menu' }),
    async (button) => { await button.click() },
    { noWaitAfter: true },
  )
}

export function navLink(page: Page, name: string) {
  openMenuOnPhone(page)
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

/** Test hesabının API'deki kimliği, adı ve rol bilgileri (UI'da göstermeden bulmak için). */
export async function whoIs(request: APIRequestContext, who: Account) {
  const response = await request.post(`${API_URL}/api/v1/auth/login`, {
    data: { email: who.email, password: who.password },
  })
  expect(response.status()).toBe(200)
  const body = await response.json()
  await request.post(`${API_URL}/api/v1/auth/logout`, {
    headers: { Authorization: `Bearer ${body.accessToken}` },
  })
  return {
    id: body.user.id as string,
    name: body.user.displayName as string,
    isModerator: Boolean(body.user.isModerator),
    verifiedStudent: body.user.verifiedStudent ?? null,
  }
}

/**
 * API üzerinden geçici oturumla temizlik işlemi çalıştırır ve çıkış yapar. Giriş başarısızsa test
 * düşer: temizlenmeyen veri sonraki çalıştırmayı bozar. `finally` içinde çağrıldığı için kontroller
 * `expect.soft` ile yapılır; testin asıl hatası gizlenmez, ikisi de raporda görünür.
 */
export async function withApiToken(
  request: APIRequestContext,
  who: Account,
  run: (headers: Record<string, string>) => Promise<void>,
) {
  const response = await request.post(`${API_URL}/api/v1/auth/login`, {
    data: { email: who.email, password: who.password },
  })
  expect.soft(response.status(), 'temizlik için giriş yapılamadı').toBe(200)
  if (response.status() !== 200) return
  const body = await response.json()
  const headers = { Authorization: `Bearer ${body.accessToken}` }
  try {
    await run(headers)
  } finally {
    await request.post(`${API_URL}/api/v1/auth/logout`, { headers }).catch(() => undefined)
  }
}

/** İstanbul saatine göre gelecek bir tarih ve saat döner (`YYYY-MM-DD`, `HH:MM`). */
export function futureIstanbulSlot(daysAhead = 30): { date: string; time: string } {
  const istanbulOffsetMs = 3 * 60 * 60 * 1000
  const target = new Date(Date.now() + daysAhead * 24 * 60 * 60 * 1000 + istanbulOffsetMs)
  return { date: target.toISOString().slice(0, 10), time: '14:00' }
}

/**
 * İlan formundaki başlangıç tarih/saat alanını doldurur.
 * Hem tek `datetime-local` (develop) hem ayrı `Date` + `Start time (Istanbul)` (#50) ile çalışır.
 */
export async function fillListingStart(page: Page, date: string, time: string) {
  const combined = page.getByLabel('Start (Istanbul time)')
  if (await combined.count()) {
    await combined.fill(`${date}T${time}`)
    return
  }
  await page.getByLabel('Date').fill(date)
  await page.getByLabel('Start time (Istanbul)').fill(time)
}

// ───────── çok hesaplı akışlar (#54) ─────────

export const API = `${API_URL}/api/v1`
/** Testlerin açtığı ilanların başlık öneki; smoke ve API senaryolarıyla aynı. */
export const PREFIX = '[smoke]'

export type Session = { token: string; id: string; name: string }

/** API'den giriş: kurulum ve temizlik için (arayüzde denenen adımlar arayüzden yapılır). */
export async function apiSession(request: APIRequestContext, who: Account): Promise<Session> {
  const response = await request.post(`${API}/auth/login`, {
    data: { email: who.email, password: who.password },
  })
  expect(response.status(), `${who.email} API girişi`).toBe(200)
  const body = await response.json()
  return { token: body.accessToken, id: body.user.id, name: body.user.displayName }
}

export function auth(session: Session) {
  return { Authorization: `Bearer ${session.token}` }
}

/** İstanbul saatine göre bugünden `days` gün sonrası, YYYY-MM-DD. */
export function istanbulDate(days: number): string {
  const date = new Date(Date.now() + days * 86_400_000)
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Istanbul' }).format(date)
}
