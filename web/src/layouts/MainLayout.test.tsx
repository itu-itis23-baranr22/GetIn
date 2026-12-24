import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { jsonResponse, renderApp, stubApi } from '@/test/utils'

describe('MainLayout atlama bağlantısı (#54)', () => {
  it('ilk Tab "Skip to main content" bağlantısına gelir ve bağlantı içeriğe gider', async () => {
    stubApi({})
    renderApp('/')

    await userEvent.tab()
    const skip = screen.getByRole('link', { name: 'Skip to main content' })
    expect(skip).toHaveFocus()
    expect(skip).toHaveAttribute('href', '#main-content')

    const main = screen.getByRole('main')
    expect(main).toHaveAttribute('id', 'main-content')
    // Odak alabilsin ama Tab sırasına girmesin.
    expect(main).toHaveAttribute('tabindex', '-1')
  })

  it('sayfa değişince görünümü en üste kaydırır', async () => {
    const scrollTo = vi.spyOn(window, 'scrollTo').mockImplementation(() => undefined)
    try {
      stubApi({
        'GET /categories': jsonResponse({ items: [] }),
        'GET /listings': jsonResponse({ page: 1, pageSize: 20, totalItems: 0, items: [] }),
      })
      renderApp('/register')
      await screen.findByRole('heading', { name: 'Create your account' })
      scrollTo.mockClear()

      await userEvent.click(screen.getByRole('link', { name: 'Discover' }))
      await screen.findByRole('heading', { name: 'Find your next activity' })

      expect(scrollTo).toHaveBeenCalledWith(0, 0)
    } finally {
      scrollTo.mockRestore()
    }
  })
})
