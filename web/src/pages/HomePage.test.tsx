import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it } from 'vitest'
import HomePage from '@/pages/HomePage'

describe('HomePage', () => {
  it('ana başlığı ve giriş/kayıt bağlantılarını gösterir', () => {
    render(
      <MemoryRouter>
        <HomePage />
      </MemoryRouter>,
    )

    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent("Don't do it alone, do it together.")
    expect(screen.getByRole('link', { name: 'Join GetIn' })).toHaveAttribute('href', '/register')
    expect(screen.getByRole('link', { name: 'I already have an account' })).toHaveAttribute('href', '/login')
  })
})
