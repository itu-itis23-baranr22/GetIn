import type { CurrentUser, PublicProfile, UpdateProfileRequest } from '../../src/api/types';
import { hikingCategory } from './categories';
import { problemResponse, sessionProblems, validationProblem } from './problems';

const mePath = '/api/v1/users/me';

export const currentUser = {
  id: '10000000-0000-4000-8000-000000000001',
  email: 'fixture.user@example.com',
  displayName: 'Fixture User',
  photoUrl: null,
  bio: null,
  bioStatus: 'visible',
  interests: [],
  verifiedStudent: null,
  pendingStudentVerification: null,
  trust: { score: null, ratingCount: 0, isNewMember: true, oftenCancels: false },
  isModerator: false,
  memberSince: '2030-01-01T12:00:00+03:00',
} satisfies CurrentUser;

export const profileRequests = {
  update: {
    bio: 'Synthetic bio awaiting moderation.',
    interests: [{ categoryId: hikingCategory.id, experienceLevel: 'beginner' }],
  } satisfies UpdateProfileRequest,
  clearInterests: { interests: [] } satisfies UpdateProfileRequest,
};

const updatedUser = {
  ...currentUser,
  bio: profileRequests.update.bio,
  bioStatus: 'under_review',
  interests: [{
    ...profileRequests.update.interests[0],
    categoryName: hikingCategory.name,
  }],
} satisfies CurrentUser;

const publicProfile = {
  id: updatedUser.id,
  displayName: updatedUser.displayName,
  photoUrl: updatedUser.photoUrl,
  bio: null,
  interests: updatedUser.interests,
  verifiedStudent: updatedUser.verifiedStudent,
  trust: updatedUser.trust,
  memberSince: updatedUser.memberSince,
  isBlockedByMe: false,
} satisfies PublicProfile;

const publicProfilePath = `/api/v1/users/${publicProfile.id}`;
const missingProfilePath = '/api/v1/users/10000000-0000-4000-8000-000000000002';

export const profileResponses = {
  getMe: {
    success: { status: 200, body: currentUser },
    ...sessionProblems(mePath),
  },
  updateMe: {
    success: { status: 200, body: updatedUser },
    clearInterests: { status: 200, body: { ...updatedUser, interests: [] } },
    ...sessionProblems(mePath),
    invalidInput: validationProblem(mePath, {
      field: 'interests.0.categoryId',
      code: 'value_error',
      message: 'Unknown category.',
    }),
  },
  getPublic: {
    success: { status: 200, body: publicProfile },
    ...sessionProblems(publicProfilePath),
    notFound: problemResponse(
      missingProfilePath, 404, 'NOT_FOUND', 'Not found', 'This user does not exist.',
    ),
  },
} as const;
