import { API_PREFIX, API_URL } from '../config';
import { ApiResponseError, readApiResponse } from './response';

let accessToken: string | null = null;
let unauthorizedHandler: (() => void) | null = null;

/** Oturum açılınca token'ı, kapanınca `null`'ı AuthProvider verir. */
export function setAccessToken(token: string | null) {
  accessToken = token;
}

/** Backend 401 ya da askıya alınmış hesap (403 ACCOUNT_SUSPENDED) dönünce çağrılır. */
export function setUnauthorizedHandler(handler: (() => void) | null) {
  unauthorizedHandler = handler;
}

/**
 * Backend'e JSON isteği atan ince sarmalayıcı. `path`, `API_PREFIX` altındaki yoldur:
 * `apiFetch('/users/me')`. Oturum varsa `Authorization: Bearer` başlığı eklenir.
 * 2xx dışı yanıtlarda `ApiResponseError` fırlatır.
 */
export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set('Accept', 'application/json');
  const token = accessToken;
  if (token && !headers.has('Authorization')) headers.set('Authorization', `Bearer ${token}`);
  // FormData'nın başlığını (sınır dizisiyle) fetch kendisi yazar.
  if (init.body !== undefined && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const response = await fetch(`${API_URL}${API_PREFIX}${path}`, { ...init, headers });
  try {
    return (await readApiResponse<T>(response)) as T;
  } catch (error) {
    const suspended = error instanceof ApiResponseError
      && error.status === 403 && error.problem?.code === 'ACCOUNT_SUSPENDED';
    const unauthorized = error instanceof ApiResponseError && error.status === 401;
    // Yanıt gelene kadar başka bir oturum açıldıysa onu kapatma.
    if ((unauthorized || suspended) && token !== null && token === accessToken) {
      unauthorizedHandler?.();
    }
    throw error;
  }
}

/** Hatanın kullanıcıya gösterilecek metni. */
export function errorMessage(error: unknown): string {
  if (error instanceof ApiResponseError) return error.message;
  return 'Could not reach GetIn. Check your connection and try again.';
}

/** Problem yanıtının makine kodu (ör. `NOT_AN_ATTENDEE`), yoksa `undefined`. */
export function problemCode(error: unknown): string | undefined {
  return error instanceof ApiResponseError ? error.problem?.code : undefined;
}

/** Alan hatalarını `{ alan: mesaj }` olarak döner (ilk mesaj kalır). */
export function fieldErrors(error: unknown): Record<string, string> {
  const result: Record<string, string> = {};
  if (!(error instanceof ApiResponseError)) return result;
  for (const item of error.problem?.errors ?? []) {
    const field = item.field.split('.').pop() ?? item.field;
    result[field] ??= item.message;
  }
  return result;
}
