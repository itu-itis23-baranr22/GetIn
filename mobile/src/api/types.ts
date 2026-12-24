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

export type VerifiedStudentBadge = { universityId: string; universityName: string };

export type Trust = {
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

// ───────── ilanlar ve katılım (app/schemas/listing.py, participation.py) ─────────

export type ListingStatus = 'draft' | 'under_review' | 'open' | 'full' | 'started' | 'completed' | 'cancelled';

export type UserSummary = {
  id: string;
  displayName: string;
  photoUrl: string | null;
  verifiedStudent: VerifiedStudentBadge | null;
  trust: Trust;
};

export type Difficulty = 'beginner' | 'intermediate' | 'advanced';
export type JoinMode = 'approval_required' | 'open';
export type Audience = 'everyone' | 'verified_students' | 'one_university' | 'club_members';
export type Cost = { type: 'free' | 'estimated'; amountPerPerson: number | null; currency: 'TRY' | null };

export type ListingSummary = {
  id: string;
  title: string;
  category: { id: string; name: string };
  startTime: string;
  durationMinutes: number;
  publicArea: { district: string; city: string; center: { lat: number; lng: number } };
  /** İlçe merkezine, tam km; istekte konum verilmediyse null. */
  distanceKm: number | null;
  capacity: number;
  /** En az katılımcı, organizatör dahil (#171); null ya da yoksa sınır yok. */
  minParticipants?: number | null;
  /** Organizatör + onaylı katılımcılar (#171). */
  participantCount?: number;
  placesLeft: number;
  waitlistOnly: boolean;
  difficulty: Difficulty;
  cost: Cost;
  joinMode: JoinMode;
  audience: Audience;
  status: ListingStatus;
  organizer: UserSummary;
  club: { id: string; name: string; logoUrl: string | null } | null;
};

export type ListingPage = { page: number; pageSize: number; totalItems: number; items: ListingSummary[] };

export type RecommendationBasis = 'interests' | 'interests_and_history';
/** `GET /recommendations` yanıtı (US-26; FR-39, FR-40). */
export type Recommendations = { basis: RecommendationBasis; items: ListingSummary[] };

export type ListingDetail = ListingSummary & {
  description: string;
  /** Yalnızca organizatöre ve onaylı katılımcılara döner (FR-13). */
  exactLocation: { lat: number; lng: number; address: string } | null;
  requirements: string | null;
  restrictedUniversity: { id: string; name: string } | null;
  viewer: {
    role: 'organizer' | 'participant' | 'applicant' | 'none';
    joinRequestId: string | null;
    joinRequestStatus: JoinRequestStatus | null;
    removalReason?: string | null;
  };
  createdAt: string;
  updatedAt: string;
  cancelledAt: string | null;
  cancelReason?: string | null;
};

export type JoinRequestStatus =
  | 'pending' | 'approved' | 'waitlisted' | 'offered' | 'rejected' | 'expired' | 'withdrawn' | 'removed';

export type JoinRequest = {
  id: string;
  listing: { id: string; title: string; startTime: string; status: ListingStatus };
  applicant: UserSummary;
  message: string | null;
  status: JoinRequestStatus;
  /** Yalnızca bekleme listesindeyken: 1 = sıradaki. */
  waitlistPosition: number | null;
  /** Yalnızca `offered` durumunda (US-20). */
  offer: { offeredAt: string; expiresAt: string } | null;
  promotedFromWaitlist: boolean;
  removalReason?: string | null;
  createdAt: string;
  updatedAt: string;
};

export type JoinRequestPage = { page: number; pageSize: number; totalItems: number; items: JoinRequest[] };

export type WithdrawResponse = { joinRequest: JoinRequest; lastMinuteCancellation: boolean };

export type Participant = {
  user: UserSummary;
  joinRequestId: string;
  approvedAt: string;
  promotedFromWaitlist: boolean;
};

export type ParticipantList = { organizer: UserSummary; items: Participant[] };

// ───────── mesaj panosu (app/schemas/message.py) ─────────

export type BoardMessage = {
  id: string;
  /** Hesabını silmiş yazarda null. */
  author: { id: string; displayName: string } | null;
  /** Silinmişse ya da bakan kullanıcıdan gizliyse (incelemede, kaldırılmış) null. */
  body: string | null;
  moderationStatus: 'visible' | 'under_review' | 'removed';
  /** Silinen mesajın gövdesi null'dur. */
  deleted: boolean;
  /** Silen; panoda izi gösterilir (US-37). Silinmişken null ise mesaj listeden çıkarılır. */
  deletedBy: 'author' | 'organizer' | null;
  /** Bakan kullanıcının silme hakkı ve son anı; süre sınırı yoksa null (#164). Eski sunucu göndermez. */
  canDelete?: boolean;
  deletableUntil?: string | null;
  createdAt: string;
  updatedAt: string;
};

export type MessageList = {
  items: BoardMessage[];
  /** Daha fazla mesaj varsa sonraki `after`; `changedSince` yanıtında hep null. */
  nextCursor: string | null;
  /** Sunucu saati; sonraki `changedSince`. */
  syncedAt: string;
};

// ───────── bildirimler (app/schemas/notification.py) ─────────

export type AppNotification = {
  id: string;
  type: string;
  title: string;
  body: string;
  target: { listingId: string | null; clubId: string | null; joinRequestId: string | null };
  readAt: string | null;
  createdAt: string;
};

/** Bildirim ekranının sekmeleri (backend: NotificationGroup). */
export type NotificationGroup = 'messages' | 'requests' | 'activities' | 'ratings' | 'account';

export type NotificationPage = {
  page: number;
  pageSize: number;
  totalItems: number;
  /** Sayfadan bağımsız, tüm okunmamışlar. */
  unreadCount: number;
  /** Sekme başına okunmamışlar; seçili sekmeden bağımsız. Eski bir sunucuda gelmez. */
  unreadByGroup: Record<NotificationGroup, number>;
  items: AppNotification[];
};

export type UserSummaryPage = { page: number; pageSize: number; totalItems: number; items: UserSummary[] };

// ───────── yoklama, puanlama, itiraz (app/schemas/rating.py) ─────────

export type AttendanceStatus = 'attended' | 'no_show' | 'unmarked';

export type Attendance = {
  windowClosesAt: string;
  finalized: boolean;
  entries: { user: UserSummary; status: AttendanceStatus }[];
};

export type RatingTasks = {
  windowOpen: boolean;
  windowClosesAt: string | null;
  attendees: { user: UserSummary; ratedByMe: boolean }[];
};

export type Rating = { id: string; rateeId: string; stars: number; createdAt: string };

export type Dispute = {
  id: string;
  listingId: string;
  status: 'pending' | 'accepted' | 'rejected';
  createdAt: string;
};

// ───────── şikâyet (US-29; backend/app/schemas/moderation.py ReportCreate) ─────────

export type ReportTarget = 'listing' | 'message' | 'user';
export type ReportReason = 'spam' | 'harassment' | 'unsafe_behaviour' | 'fake_listing' | 'other';

export type ReportInput = {
  targetType: ReportTarget;
  targetId: string;
  reason: ReportReason;
  comment: string | null;
};
