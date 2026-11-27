import { render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import HomePage from '@/pages/HomePage'

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('HomePage', () => {
  it('uygulama adını gösterir', () => {
    vi.stubGlobal('fetch', vi.fn(() => new Promise(() => {})))
    render(<HomePage />)

    expect(screen.getByRole('heading', { name: 'GetIn' })).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('kontrol ediliyor')
  })

  it('backend ayaktaysa başarılı durumunu gösterir', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(new Response(JSON.stringify({ status: 'ok' }), { status: 200 })),
    )
    render(<HomePage />)

    expect(await screen.findByText('Backend bağlantısı başarılı')).toBeInTheDocument()
  })

  it('backend’e ulaşılamazsa hata durumunu gösterir', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    render(<HomePage />)

    expect(await screen.findByText('Backend’e ulaşılamadı')).toBeInTheDocument()
  })
})
