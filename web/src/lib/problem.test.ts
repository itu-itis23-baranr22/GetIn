import { describe, expect, it } from 'vitest'
import { ApiError } from '@/lib/api'
import { errorMessage, fieldErrorMap, toProblem } from '@/lib/problem'

describe('problem', () => {
  const validation = new ApiError(422, {
    code: 'VALIDATION_FAILED',
    title: 'Invalid input',
    detail: 'Some fields are invalid.',
    errors: [
      { field: 'email', code: 'value_error', message: 'Bad email' },
      { field: 'email', code: 'other', message: 'Second message' },
      { field: 'password', code: 'too_short', message: 'Too short' },
    ],
  })

  it('ApiError gövdesini Problem’e çevirir', () => {
    expect(toProblem(validation)).toMatchObject({
      status: 422,
      code: 'VALIDATION_FAILED',
      detail: 'Some fields are invalid.',
    })
    expect(toProblem(new Error('x'))).toBeNull()
  })

  it('alan başına ilk mesajı verir', () => {
    expect(fieldErrorMap(toProblem(validation))).toEqual({
      email: 'Bad email',
      password: 'Too short',
    })
  })

  it('beklenmeyen gövdede yalnızca durum kodu kalır', () => {
    expect(toProblem(new ApiError(500, '<html>'))).toEqual({ status: 500, errors: [] })
  })

  it('kullanıcı mesajını detail, title ya da genel metinden seçer', () => {
    expect(errorMessage(validation)).toBe('Some fields are invalid.')
    expect(errorMessage(new ApiError(500, { title: 'Server error' }))).toBe('Server error')
    expect(errorMessage(new ApiError(500, undefined))).toBe('Something went wrong. Please try again.')
    expect(errorMessage(new TypeError('Failed to fetch'))).toContain('Could not reach the server')
  })
})
