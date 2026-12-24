import type {
  Attendance,
  JoinRequest,
  JoinRequestPage,
  ListingDetail,
  ListingPage,
  PublicProfile,
  RatingTasks,
  TokenResponse,
  UserSummary,
  UserSummaryPage,
} from '../../src/api/types';
import { currentUser } from './profile';

// Shapes from backend/app/schemas/{listing,participation,rating,user}.py (#49).

const newTrust = { score: null, ratingCount: 0, isNewMember: true, oftenCancels: false };

export const me: UserSummary = {
  id: currentUser.id,
  displayName: currentUser.displayName,
  photoUrl: null,
  verifiedStudent: null,
  trust: newTrust,
};

export const ece: UserSummary = {
  id: '20000000-0000-4000-8000-000000000002',
  displayName: 'Ece Kaya',
  photoUrl: null,
  verifiedStudent: null,
  trust: { score: 4.26, ratingCount: 7, isNewMember: false, oftenCancels: false },
};

export const mert: UserSummary = {
  id: '20000000-0000-4000-8000-000000000003',
  displayName: 'Mert Demir',
  photoUrl: null,
  verifiedStudent: null,
  trust: { score: 2.5, ratingCount: 4, isNewMember: false, oftenCancels: true },
};

export const session: TokenResponse = {
  accessToken: 'fixture-token',
  tokenType: 'bearer',
  expiresAt: '2030-01-08T12:00:00+03:00',
  user: currentUser,
};

export const listingId = '30000000-0000-4000-8000-000000000001';

export function listing(
  role: ListingDetail['viewer']['role'],
  organizer: UserSummary = ece,
  overrides: Partial<ListingDetail> = {},
): ListingDetail {
  return {
    id: listingId,
    title: 'Belgrad Ormanı sabah yürüyüşü',
    category: { id: '40000000-0000-4000-8000-000000000001', name: 'Hiking' },
    startTime: '2030-01-04T09:00:00+03:00',
    durationMinutes: 120,
    publicArea: { district: 'Sarıyer', city: 'İstanbul', center: { lat: 41.17, lng: 29.05 } },
    distanceKm: null,
    capacity: 8,
    placesLeft: 3,
    waitlistOnly: false,
    minParticipants: null,
    participantCount: (overrides.capacity ?? 8) - (overrides.placesLeft ?? 3),
    difficulty: 'beginner',
    cost: { type: 'free', amountPerPerson: null, currency: null },
    joinMode: 'approval_required',
    audience: 'everyone',
    status: 'completed',
    organizer,
    club: null,
    description: 'Synthetic description.',
    exactLocation: null,
    requirements: null,
    restrictedUniversity: null,
    viewer: { role, joinRequestId: null, joinRequestStatus: null },
    createdAt: '2030-01-01T12:00:00+03:00',
    updatedAt: '2030-01-01T12:00:00+03:00',
    cancelledAt: null,
    cancelReason: null,
    ...overrides,
  };
}

export function joinRequest(
  status: JoinRequest['status'],
  overrides: Partial<JoinRequest> = {},
): JoinRequest {
  return {
    id: '50000000-0000-4000-8000-000000000001',
    listing: { id: listingId, title: 'Belgrad Ormanı sabah yürüyüşü', startTime: '2030-01-04T09:00:00+03:00', status: 'open' },
    applicant: me,
    message: null,
    status,
    waitlistPosition: null,
    offer: null,
    promotedFromWaitlist: false,
    createdAt: '2030-01-02T10:00:00+03:00',
    updatedAt: '2030-01-02T10:00:00+03:00',
    ...overrides,
  };
}

export const ratingTasks: RatingTasks = {
  windowOpen: true,
  windowClosesAt: '2030-01-12T11:00:00+03:00',
  attendees: [
    { user: ece, ratedByMe: false },
    { user: mert, ratedByMe: true },
  ],
};

export const attendance: Attendance = {
  windowClosesAt: '2030-01-05T11:00:00+03:00',
  finalized: false,
  entries: [
    { user: ece, status: 'unmarked' },
    { user: mert, status: 'unmarked' },
  ],
};

export const organizedPage: ListingPage = {
  page: 1,
  pageSize: 50,
  totalItems: 1,
  items: [{ ...listing('organizer', me), id: '30000000-0000-4000-8000-000000000009', title: 'Moda sahil koşusu', startTime: '2030-01-02T08:00:00+03:00' }],
};

export const joinedPage: JoinRequestPage = {
  page: 1,
  pageSize: 100,
  totalItems: 2,
  items: [
    joinRequest('approved', { id: 'j1', listing: { id: listingId, title: 'Belgrad Ormanı sabah yürüyüşü', startTime: '2030-01-04T09:00:00+03:00', status: 'completed' } }),
    joinRequest('approved', { id: 'j2', listing: { id: '30000000-0000-4000-8000-000000000010', title: 'Upcoming climbing', startTime: '2030-02-01T09:00:00+03:00', status: 'open' } }),
  ],
};

export const mertProfile: PublicProfile = {
  ...mert,
  bio: 'Synthetic bio.',
  interests: [],
  memberSince: '2030-01-01T12:00:00+03:00',
  isBlockedByMe: false,
};

export const blocksPage: UserSummaryPage = { page: 1, pageSize: 50, totalItems: 1, items: [mert] };
