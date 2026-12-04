import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { jsonResponse, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

describe('HomePage', () => {
  it('giriş yapmamış ziyaretçiye başlığı ve kayıt/giriş bağlantılarını gösterir', () => {
    renderApp('/')

    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent("Don't do it alone, do it together.")
    expect(screen.getByRole('link', { name: 'Join GetIn' })).toHaveAttribute('href', '/register')
    expect(screen.getByRole('link', { name: 'I already have an account' })).toHaveAttribute('href', '/login')
  })

  it('giriş yapmış kullanıcıya profil bağlantısını gösterir', async () => {
    startSignedIn()
    stubApi({ 'GET /users/me': jsonResponse(USER) })
    renderApp('/')

    expect(await screen.findByRole('link', { name: 'View your profile' })).toHaveAttribute('href', '/profile')
    expect(screen.queryByRole('link', { name: 'Join GetIn' })).not.toBeInTheDocument()
  })
})
