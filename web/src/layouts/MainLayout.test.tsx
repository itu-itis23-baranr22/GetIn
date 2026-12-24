import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { renderApp, stubApi } from '@/test/utils'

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

  it('yeni sayfaya geçince en üste kaydırır, geri tuşunda (POP) konumu korur', async () => {
    const scrollTo = vi.spyOn(window, 'scrollTo').mockImplementation(() => undefined)
    try {
      stubApi({})
      const router = renderApp('/')
      await screen.findByRole('link', { name: 'Join GetIn' })
      scrollTo.mockClear()

      await userEvent.click(screen.getByRole('link', { name: 'Sign up' }))
      await screen.findByRole('heading', { name: 'Create your account' })
      expect(scrollTo).toHaveBeenCalledWith(0, 0)

      scrollTo.mockClear()
      await router.navigate(-1)
      await screen.findByRole('link', { name: 'Join GetIn' })
      expect(scrollTo).not.toHaveBeenCalled()
    } finally {
      scrollTo.mockRestore()
    }
  })
})
