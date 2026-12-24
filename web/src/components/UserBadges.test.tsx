import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { OftenCancelsBadge, StudentBadge } from '@/components/UserBadges'

describe('kullanıcı rozetleri', () => {
  it('FR-08: doğrulanmış öğrenci rozeti simge ve üniversite adıyla görünür', () => {
    const { container } = render(<StudentBadge student={{ universityName: 'ITU' }} />)
    expect(screen.getByText('Verified student · ITU')).toBeInTheDocument()
    // Simge süstür: ekran okuyucu yalnızca metni okur.
    expect(container.querySelector('svg')?.closest('[aria-hidden]')).not.toBeNull()
  })

  it('FR-54: "Often cancels" uyarısı simgeyle görünür', () => {
    const { container } = render(<OftenCancelsBadge trust={{ oftenCancels: true }} />)
    expect(screen.getByText('Often cancels')).toBeInTheDocument()
    expect(container.querySelector('svg')).toBeInTheDocument()
  })

  it('`iconOnly`: yalnızca simge görünür, metin ekran okuyucuda ve ipucunda kalır', () => {
    render(<StudentBadge student={{ universityName: 'ITU' }} iconOnly />)
    expect(screen.getByText('Verified student · ITU')).toHaveClass('sr-only')
    expect(screen.getByTitle('Verified student · ITU')).toBeInTheDocument()
  })

  it('rozeti olmayan kullanıcıda hiçbir şey göstermez', () => {
    const { container } = render(
      <>
        <StudentBadge student={null} />
        <OftenCancelsBadge trust={{ oftenCancels: false }} />
      </>,
    )
    expect(container).toBeEmptyDOMElement()
  })
})
