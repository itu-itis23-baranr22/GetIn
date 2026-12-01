import { describe, expect, it } from 'vitest'
import { validateLogin, validateRegister, type RegisterValues } from '@/lib/validation'

const VALID: RegisterValues = {
  name: 'Ada Lovelace',
  email: 'ada@example.com',
  password: 'correct-horse',
  isAdult: true,
  privacyNoticeAccepted: true,
}

describe('validateRegister', () => {
  it('geçerli değerlerde hata döndürmez', () => {
    expect(validateRegister(VALID)).toEqual({})
  })

  it('boşlukla dolu adı boş sayar, 60 karakteri aşanı reddeder', () => {
    expect(validateRegister({ ...VALID, name: '   ' }).name).toBeDefined()
    expect(validateRegister({ ...VALID, name: 'a'.repeat(61) }).name).toBeDefined()
    expect(validateRegister({ ...VALID, name: 'a'.repeat(60) }).name).toBeUndefined()
  })

  it('geçersiz e-postayı reddeder', () => {
    for (const email of ['', 'ada', 'ada@', 'ada@example', 'a da@example.com']) {
      expect(validateRegister({ ...VALID, email }).email, email).toBeDefined()
    }
  })

  it('şifre 8 karakterden kısaysa ya da 72 byte’ı aşıyorsa reddeder', () => {
    expect(validateRegister({ ...VALID, password: '1234567' }).password).toBeDefined()
    expect(validateRegister({ ...VALID, password: '12345678' }).password).toBeUndefined()
    expect(validateRegister({ ...VALID, password: 'a'.repeat(72) }).password).toBeUndefined()
    expect(validateRegister({ ...VALID, password: 'a'.repeat(73) }).password).toBeDefined()
    // ş 2 byte: 37 harf = 74 byte
    expect(validateRegister({ ...VALID, password: 'ş'.repeat(37) }).password).toBeDefined()
  })

  it('yaş ve gizlilik onayı olmadan reddeder', () => {
    const errors = validateRegister({ ...VALID, isAdult: false, privacyNoticeAccepted: false })
    expect(errors.isAdult).toBeDefined()
    expect(errors.privacyNoticeAccepted).toBeDefined()
  })
})

describe('validateLogin', () => {
  it('e-posta biçimini ve şifrenin dolu olmasını kontrol eder', () => {
    expect(validateLogin({ email: 'ada@example.com', password: 'x' })).toEqual({})
    expect(validateLogin({ email: 'ada', password: '' })).toEqual({
      email: expect.any(String),
      password: expect.any(String),
    })
  })
})
