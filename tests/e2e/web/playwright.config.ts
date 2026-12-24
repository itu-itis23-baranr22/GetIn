import { defineConfig, devices } from '@playwright/test'

// Canlı web uygulamasına karşı uçtan uca testler (#54). Adresler ortam değişkeniyle değişir.
export const WEB_URL = process.env.E2E_WEB_URL ?? 'https://get-in-orpin.vercel.app'
export const API_URL = process.env.E2E_API_URL ?? 'https://getin-api.onrender.com'

export default defineConfig({
  testDir: './specs',
  globalSetup: './global-setup.ts',
  // Testler aynı test hesaplarını kullanır; sırayla çalışsınlar.
  workers: 1,
  fullyParallel: false,
  retries: process.env.CI ? 1 : 0,
  timeout: 60_000,
  expect: { timeout: 15_000 },
  reporter: [['list'], ['html', { open: 'never' }], ['./summary-reporter.ts']],
  use: {
    baseURL: WEB_URL,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'] } },
    // Telefon tarayıcısı: aynı senaryolar dar ekranda (yerel mobil uygulama değil).
    { name: 'phone', use: { ...devices['Pixel 7'] } },
  ],
})
