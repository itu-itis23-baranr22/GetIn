import { hikingCategory } from './categories';

// Provisional OpenAPI examples: ListingDetailParticipant and ListingDetailVisitor.
// Keep draft-only display data so UI states can be exercised (see README).
const listing = {
  id: "5b1d9a2e-0c3f-4b8e-a6d7-1e2f3a4b5c6d",
  title: "Belgrad Ormanı sabah yürüyüşü",
  description: "Kolay tempolu 8 km yürüyüş, ardından kahvaltı. Yeni başlayanlar da gelebilir.",
  startTime: "2026-11-28T09:00:00+03:00",
  durationMinutes: 180,
  publicArea: {
    district: "Sarıyer",
    city: "İstanbul",
    center: {
      lat: 41.167,
      lng: 29.05
    }
  },
  capacity: 8,
  placesLeft: 3,
  waitlistOnly: false,
  minParticipants: null,
  participantCount: 5,
  difficulty: "beginner",
  requirements: "Rahat yürüyüş ayakkabısı ve su.",
  cost: {
    type: "free",
    amountPerPerson: null,
    currency: null
  },
  joinMode: "approval_required",
  audience: "everyone",
  restrictedUniversity: null,
  status: "open",
  organizer: {
    id: "3f2b8c1e-6a4d-4e7b-9c1a-2d5e8f7a9b10",
    displayName: "Deniz Yılmaz",
    photoUrl: "https://cdn.example.com/avatars/deniz.jpg",
    verifiedStudent: {
      universityId: "0f1e2d3c-4b5a-4968-8776-655443322110",
      universityName: "İstanbul Teknik Üniversitesi"
    },
    trust: {
      score: 4.6,
      ratingCount: 12,
      isNewMember: false,
      oftenCancels: false
    }
  },
  club: null,
  moderationStatus: "visible",
  createdAt: "2026-11-20T14:05:00+03:00",
  updatedAt: "2026-11-20T14:05:00+03:00",
  category: { id: hikingCategory.id, name: hikingCategory.name },
  cancelledAt: null,
  cancelReason: null,
} as const;

export const listingDetailResponses = {
  asApprovedParticipant: {
    status: 200,
    body: {
      ...listing,
      exactLocation: {
        lat: 41.1795,
        lng: 28.985,
        address: "Neşet Suyu girişi, Bahçeköy, Sarıyer/İstanbul"
      },
      distanceKm: 9,
      viewer: {
        role: "participant",
        joinRequestId: "9a8b7c6d-5e4f-4a3b-8c2d-1e0f9a8b7c6d",
        joinRequestStatus: "approved"
      },
    },
  },
  asVisitor: {
    status: 200,
    body: {
      ...listing,
      exactLocation: null,
      distanceKm: null,
      viewer: { role: 'none', joinRequestId: null, joinRequestStatus: null },
    },
  },
} as const;
