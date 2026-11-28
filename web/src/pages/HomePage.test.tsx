import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import HomePage from '@/pages/HomePage'

afterEach(() => {
  vi.unstubAllGlobals()
})

function renderPage() {
  return render(
    <MemoryRouter>
      <HomePage />
    </MemoryRouter>,
  )
}

describe('HomePage', () => {
  it('ana başlığı ve giriş/kayıt bağlantılarını gösterir', () => {
    vi.stubGlobal('fetch', vi.fn(() => new Promise(() => {})))
    renderPage()

    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Yalnız yapma, birlikte yap.')
    expect(screen.getByRole('link', { name: 'Hemen katıl' })).toHaveAttribute('href', '/kayit')
    expect(screen.getByRole('link', { name: 'Giriş yap' })).toHaveAttribute('href', '/giris')
    expect(screen.getByRole('status')).toHaveTextContent('kontrol ediliyor')
  })

  it('backend ayaktaysa başarılı durumunu gösterir', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(new Response(JSON.stringify({ status: 'ok' }), { status: 200 })),
    )
    renderPage()

    expect(await screen.findByText('Backend bağlantısı başarılı')).toBeInTheDocument()
  })

  it('backend’e ulaşılamazsa hata durumunu gösterir', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    renderPage()

    expect(await screen.findByText('Backend’e ulaşılamadı')).toBeInTheDocument()
  })
})
