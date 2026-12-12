import type { ApiFieldError, ApiProblem } from './types';

export class ApiResponseError extends Error {
  constructor(
    readonly status: number,
    readonly problem?: ApiProblem,
    readonly retryAfter?: string,
  ) {
    super(problem?.detail ?? problem?.title ?? `API request failed (${status})`);
    this.name = 'ApiResponseError';
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function isFieldError(value: unknown): value is ApiFieldError {
  return isRecord(value)
    && typeof value.field === 'string'
    && typeof value.code === 'string'
    && typeof value.message === 'string';
}

function isProblem(value: unknown, status: number): value is ApiProblem {
  return isRecord(value)
    && value.status === status
    && typeof value.title === 'string'
    && typeof value.code === 'string'
    && (value.type === undefined || typeof value.type === 'string')
    && (value.detail === undefined || typeof value.detail === 'string')
    && (value.instance === undefined || typeof value.instance === 'string')
    && (value.errors === undefined || (Array.isArray(value.errors) && value.errors.every(isFieldError)));
}

type HttpResponse = Pick<Response, 'ok' | 'status' | 'headers' | 'json'>;

export async function readApiResponse<T>(response: HttpResponse): Promise<T | undefined> {
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => undefined);
    const problem = isProblem(body, response.status) ? body : undefined;
    throw new ApiResponseError(
      response.status,
      problem,
      response.headers.get('Retry-After') ?? undefined,
    );
  }

  // Password reset request returns a bodyless 202 without a media type.
  // Other endpoints, such as student verification, can send JSON with 202.
  if (response.status === 204 || (response.status === 202 && !response.headers.has('Content-Type'))) {
    return undefined;
  }

  return response.json();
}
