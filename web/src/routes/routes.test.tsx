import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { routes } from '@/routes/routes'

afterEach(() => {
  vi.unstubAllGlobals()
  document.documentElement.classList.remove('light')
  localStorage.clear()
})

function renderAt(path: string) {
  vi.stubGlobal('fetch', vi.fn(() => new Promise(() => {})))
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  return render(<RouterProvider router={router} />)
}

describe('routes', () => {
  it('ana sayfayı navbar ve footer ile birlikte gösterir', () => {
    renderAt('/')

    expect(screen.getByRole('navigation', { name: 'Main navigation' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('together')
    expect(screen.getByRole('contentinfo')).toBeInTheDocument()
  })

  it('navbar’dan giriş sayfasına gidilir', async () => {
    renderAt('/')

    await userEvent.click(screen.getByRole('link', { name: 'Sign in' }))

    expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeInTheDocument()
  })

  it('bilinmeyen adreste 404 sayfasını gösterir', () => {
    renderAt('/yok-boyle-bir-sayfa')

    expect(screen.getByRole('heading', { name: 'Page not found' })).toBeInTheDocument()
  })

  it('tema düğmesi koyudan açığa geçirir', async () => {
    renderAt('/')

    await userEvent.click(screen.getByRole('button', { name: 'Switch to light theme' }))

    expect(document.documentElement).toHaveClass('light')
    expect(screen.getByRole('button', { name: 'Switch to dark theme' })).toBeInTheDocument()
  })
})
