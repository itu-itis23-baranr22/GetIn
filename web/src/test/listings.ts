import type { ListingDetail } from '@/lib/listings-api'
import { USER } from '@/test/utils'

export const LISTING_ID = '44444444-4444-4444-8444-444444444444'
export const HIKING = '22222222-2222-4222-8222-222222222222'
export const CHESS = '33333333-3333-4333-8333-333333333333'
export const CATEGORIES = {
  items: [
    { id: HIKING, name: 'Hiking', description: 'Trails' },
    { id: CHESS, name: 'Chess', description: 'Boards' },
  ],
}

/** Testlerde "bugün" 2026-12-04; ilan ileri bir tarihte. */
export function listing(overrides: Partial<ListingDetail> = {}): ListingDetail {
  return {
    id: LISTING_ID,
    title: 'Belgrad Forest walk',
    category: { id: HIKING, name: 'Hiking' },
    startTime: '2027-01-10T09:00:00+03:00',
    durationMinutes: 150,
    publicArea: { district: 'Sarıyer', city: 'İstanbul', center: { lat: 41.17, lng: 28.98 } },
    distanceKm: null,
    capacity: 8,
    placesLeft: 5,
    waitlistOnly: false,
    difficulty: 'beginner',
    cost: { type: 'free', amountPerPerson: null, currency: null },
    joinMode: 'approval_required',
    audience: 'everyone',
    status: 'open',
    organizer: {
      id: USER.id,
      displayName: USER.displayName,
      photoUrl: null,
      verifiedStudent: null,
      trust: USER.trust,
    },
    club: null,
    description: 'An easy 8 km loop.',
    exactLocation: { lat: 41.1795, lng: 28.985, address: 'Neşet Suyu entrance' },
    requirements: null,
    restrictedUniversity: null,
    viewer: { role: 'organizer', joinRequestId: null, joinRequestStatus: null },
    moderationStatus: 'visible',
    createdAt: '2026-12-01T10:00:00+03:00',
    updatedAt: '2026-12-01T10:00:00+03:00',
    cancelledAt: null,
    ...overrides,
  }
}

/** Başka birinin ilanı, ziyaretçinin gözünden: tam nokta yok (FR-13). */
export function othersListing(overrides: Partial<ListingDetail> = {}): ListingDetail {
  return listing({
    organizer: {
      id: '55555555-5555-4555-8555-555555555555',
      displayName: 'Grace Hopper',
      photoUrl: null,
      verifiedStudent: null,
      trust: { score: 4.6, ratingCount: 12, isNewMember: false, oftenCancels: true },
    },
    exactLocation: null,
    viewer: { role: 'none', joinRequestId: null, joinRequestStatus: null },
    ...overrides,
  })
}
