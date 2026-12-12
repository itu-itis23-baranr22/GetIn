import type { ApiFieldError, ApiProblem } from '../../src/api/types';

export function problemResponse<const Status extends number>(
  instance: string,
  status: Status,
  code: string,
  title: string,
  detail: string,
  headers?: Record<string, string>,
  errors?: ApiFieldError[],
) {
  return {
    status,
    headers: { 'Content-Type': 'application/problem+json', ...headers },
    body: {
      type: 'about:blank',
      title,
      status,
      code,
      detail,
      instance,
      ...(errors && { errors }),
    } satisfies ApiProblem,
  };
}

export function validationProblem(instance: string, ...errors: ApiFieldError[]) {
  return problemResponse(
    instance,
    422,
    'VALIDATION_FAILED',
    'Invalid input',
    'Some fields are invalid. Correct them and try again.',
    undefined,
    errors,
  );
}

export function suspendedProblem(instance: string) {
  return problemResponse(
    instance,
    403,
    'ACCOUNT_SUSPENDED',
    'Account suspended',
    'Your account is suspended until 2030-01-03T12:00:00+03:00.',
  );
}

export function sessionProblems(instance: string) {
  return {
    unauthenticated: problemResponse(
      instance,
      401,
      'UNAUTHENTICATED',
      'Sign-in required',
      'Sign in to continue.',
      { 'WWW-Authenticate': 'Bearer' },
    ),
    suspended: suspendedProblem(instance),
  };
}
