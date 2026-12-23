import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it } from 'vitest'
import ListingCard from '@/components/discover/ListingCard'
import type { ListingSummary } from '@/lib/discover'
import { othersListing } from '@/test/listings'

function card(overrides: Partial<ListingSummary> = {}) {
  render(
    <MemoryRouter>
      <ListingCard listing={{ ...othersListing(), ...overrides } as ListingSummary} />
    </MemoryRouter>,
  )
}

describe('ListingCard: en az katılımcı (#171)', () => {
  it('kural yoksa gösterge yok', () => {
    card()
    expect(screen.queryByText(/needed|Minimum reached/)).not.toBeInTheDocument()
  })

  it('"X / Y needed" gösterir', () => {
    card({ minParticipants: 11, participantCount: 6, capacity: 14, placesLeft: 8 })
    expect(screen.getByText('6 / 11 needed')).toBeInTheDocument()
  })

  it('sayıya ulaşıldıysa "Minimum reached" gösterir', () => {
    card({ minParticipants: 4, participantCount: 5 })
    expect(screen.getByText('Minimum reached')).toBeInTheDocument()
  })

  it('kapanmış ilanda gösterge yok', () => {
    card({ minParticipants: 11, participantCount: 6, status: 'cancelled' })
    expect(screen.queryByText('6 / 11 needed')).not.toBeInTheDocument()
  })
})
