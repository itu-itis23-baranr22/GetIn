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

    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent("Don't do it alone, do it together.")
    expect(screen.getByRole('link', { name: 'Join GetIn' })).toHaveAttribute('href', '/register')
    expect(screen.getByRole('link', { name: 'I already have an account' })).toHaveAttribute('href', '/login')
    expect(screen.getByRole('status')).toHaveTextContent('Checking backend')
  })

  it('backend ayaktaysa başarılı durumunu gösterir', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(new Response(JSON.stringify({ status: 'ok' }), { status: 200 })),
    )
    renderPage()

    expect(await screen.findByText('Backend connection successful')).toBeInTheDocument()
  })

  it('backend’e ulaşılamazsa hata durumunu gösterir', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    renderPage()

    expect(await screen.findByText('Could not reach the backend')).toBeInTheDocument()
  })
})
