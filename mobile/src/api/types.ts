// Provisional wire types verified against the FastAPI schemas at develop 50c6944.
// See tests/fixtures/README.md for the OpenAPI revision and known differences.
export type RegisterRequest = {
  name: string;
  email: string;
  password: string;
  isAdult: true;
  privacyNoticeAccepted: true;
};

export type LoginRequest = { email: string; password: string };

export type PasswordResetRequest = { email: string };

export type PasswordResetConfirm = { token: string; newPassword: string };

export type TokenResponse = {
  accessToken: string;
  tokenType: 'bearer';
  expiresAt: string;
  user: CurrentUser;
};

export type ExperienceLevel = 'beginner' | 'intermediate' | 'advanced';

export type InterestInput = {
  categoryId: string;
  experienceLevel: ExperienceLevel;
};

type Interest = InterestInput & { categoryName: string };

type VerifiedStudentBadge = { universityId: string; universityName: string };

type Trust = {
  score: number | null;
  ratingCount: number;
  isNewMember: boolean;
  oftenCancels: boolean;
};

type ProfileFields = {
  id: string;
  displayName: string;
  photoUrl: string | null;
  bio: string | null;
  interests: Interest[];
  verifiedStudent: VerifiedStudentBadge | null;
  trust: Trust;
  memberSince: string;
};

export type PublicProfile = ProfileFields & { isBlockedByMe: boolean };

export type CurrentUser = ProfileFields & {
  email: string;
  bioStatus: 'visible' | 'under_review' | 'removed';
  pendingStudentVerification: { email: string; expiresAt: string } | null;
  isModerator: boolean;
};

export type UpdateProfileRequest = {
  displayName?: string;
  photoUrl?: string | null;
  bio?: string | null;
  interests?: InterestInput[];
};

export type Category = { id: string; name: string; description: string };
export type CategoryList = { items: Category[] };

export type ApiFieldError = { field: string; code: string; message: string };

export type ApiProblem = {
  type?: string;
  title: string;
  status: number;
  code: string;
  detail?: string;
  instance?: string;
  errors?: ApiFieldError[];
};
