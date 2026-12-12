import { ApiError } from '@/lib/api'

/** Backend'in application/problem+json hata gövdesindeki alan hatası (RFC 9457). */
export interface FieldError {
  field: string
  code: string
  message: string
}

export interface Problem {
  status: number
  code?: string
  title?: string
  detail?: string
  errors: FieldError[]
}

/** ApiError'ın gövdesini Problem'e çevirir; gövde beklenen biçimde değilse yalnızca durum kodu kalır. */
export function toProblem(error: unknown): Problem | null {
  if (!(error instanceof ApiError)) return null
  const body = (typeof error.body === 'object' && error.body !== null ? error.body : {}) as Record<
    string,
    unknown
  >
  const errors = Array.isArray(body.errors)
    ? body.errors.filter(
        (item): item is FieldError =>
          typeof item === 'object' &&
          item !== null &&
          typeof (item as FieldError).field === 'string' &&
          typeof (item as FieldError).message === 'string',
      )
    : []
  return {
    status: error.status,
    code: typeof body.code === 'string' ? body.code : undefined,
    title: typeof body.title === 'string' ? body.title : undefined,
    detail: typeof body.detail === 'string' ? body.detail : undefined,
    errors,
  }
}

/** Alan adına göre ilk hata mesajı: `{ email: 'This email address is already in use' }`. */
export function fieldErrorMap(problem: Problem | null): Record<string, string> {
  const map: Record<string, string> = {}
  for (const error of problem?.errors ?? []) {
    if (!(error.field in map)) map[error.field] = error.message
  }
  return map
}

/** Kullanıcıya gösterilecek genel hata mesajı. */
export function errorMessage(error: unknown): string {
  const problem = toProblem(error)
  if (problem) return problem.detail ?? problem.title ?? 'Something went wrong. Please try again.'
  if (error instanceof TypeError) {
    return 'Could not reach the server. Check your connection and try again.'
  }
  return 'Something went wrong. Please try again.'
}
