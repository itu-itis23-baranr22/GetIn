// Provisional OpenAPI examples: JoinRequestPending and JoinRequestWaitlisted.
const joinRequest = {
  id: "9a8b7c6d-5e4f-4a3b-8c2d-1e0f9a8b7c6d",
  applicant: {
    id: "7c9e6679-7425-40de-944b-e07fc1f90ae7",
    displayName: "Ece Kaya",
    photoUrl: null,
    verifiedStudent: null,
    trust: {
      score: null,
      ratingCount: 1,
      isNewMember: true,
      oftenCancels: false
    }
  },
  offer: null,
  promotedFromWaitlist: false,
  createdAt: "2026-11-21T10:12:00+03:00",
  updatedAt: "2026-11-21T10:12:00+03:00"
} as const;

const listing = {
  id: "5b1d9a2e-0c3f-4b8e-a6d7-1e2f3a4b5c6d",
  title: "Belgrad Ormanı sabah yürüyüşü",
  startTime: "2026-11-28T09:00:00+03:00",
  status: "open"
} as const;

export const joinRequestResponses = {
  pending: {
    status: 201,
    body: {
      ...joinRequest,
      listing,
      message: "Merhaba, ilk yürüyüşüm olacak, katılabilir miyim?",
      status: 'pending',
      waitlistPosition: null,
    },
  },
  waitlisted: {
    status: 201,
    body: {
      ...joinRequest,
      listing: { ...listing, status: 'full' },
      message: null,
      status: 'waitlisted',
      waitlistPosition: 2,
    },
  },
} as const;
