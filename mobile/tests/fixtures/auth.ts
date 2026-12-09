import type {
  LoginRequest,
  PasswordResetConfirm,
  PasswordResetRequest,
  RegisterRequest,
  TokenResponse,
} from '../../src/api/types';
import { currentUser } from './profile';
import { problemResponse, sessionProblems, suspendedProblem, validationProblem } from './problems';

const registerPath = '/api/v1/auth/register';
const loginPath = '/api/v1/auth/login';
const requestResetPath = '/api/v1/auth/password-reset/request';
const confirmResetPath = '/api/v1/auth/password-reset/confirm';

const login = {
  email: currentUser.email,
  password: 'fixture-only-password',
} satisfies LoginRequest;

export const authRequests = {
  register: {
    ...login,
    name: currentUser.displayName,
    isAdult: true,
    privacyNoticeAccepted: true,
  } satisfies RegisterRequest,
  login,
  requestReset: { email: currentUser.email } satisfies PasswordResetRequest,
  confirmReset: {
    token: 'fixture-only-reset-token',
    newPassword: 'fixture-only-new-password',
  } satisfies PasswordResetConfirm,
};

const tokenResponse = {
  accessToken: 'fixture-only-access-token',
  tokenType: 'bearer',
  expiresAt: '2030-01-02T12:00:00+03:00',
  user: currentUser,
} satisfies TokenResponse;

export const authResponses = {
  register: {
    success: { status: 201, body: tokenResponse },
    duplicateEmail: problemResponse(
      registerPath,
      409,
      'EMAIL_ALREADY_REGISTERED',
      'Email address already registered',
      'This email address is already in use',
    ),
    bannedEmail: problemResponse(
      registerPath,
      409,
      'EMAIL_BANNED',
      'Email address cannot be used',
      'This email address belongs to a banned account and cannot be used again.',
    ),
    invalidInput: validationProblem(registerPath, {
      field: 'isAdult',
      code: 'value_error',
      message: 'GetIn is only for adults. You must be at least 18 years old.',
    }),
  },
  login: {
    success: { status: 200, body: tokenResponse },
    invalidCredentials: problemResponse(
      loginPath, 401, 'INVALID_CREDENTIALS', 'Sign-in failed', 'Email address or password is wrong',
    ),
    suspended: suspendedProblem(loginPath),
    invalidInput: validationProblem(loginPath, {
      field: 'password',
      code: 'string_too_short',
      message: 'String should have at least 1 character',
    }),
    rateLimited: problemResponse(
      loginPath,
      429,
      'TOO_MANY_LOGIN_ATTEMPTS',
      'Too many attempts',
      'Too many attempts, please try again in 15 minutes',
      { 'Retry-After': '900' },
    ),
  },
  logout: {
    success: { status: 204, body: null },
    ...sessionProblems('/api/v1/auth/logout'),
  },
  requestReset: {
    success: { status: 202, body: null },
    invalidInput: validationProblem(requestResetPath, {
      field: 'email',
      code: 'string_too_short',
      message: 'String should have at least 1 character',
    }),
  },
  confirmReset: {
    success: { status: 204, body: null },
    invalidToken: problemResponse(
      confirmResetPath,
      400,
      'RESET_TOKEN_INVALID',
      'Link invalid',
      'This link has expired or was already used. Request a new one.',
    ),
    invalidInput: validationProblem(confirmResetPath, {
      field: 'newPassword',
      code: 'value_error',
      message: 'Password must have at least 8 characters.',
    }),
  },
} as const;
