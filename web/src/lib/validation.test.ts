import { describe, expect, it } from 'vitest'
import {
  passwordError,
  validateLogin,
  validatePhoto,
  validateProfile,
  validateRegister,
  validateResetPassword,
  type ProfileValues,
  type RegisterValues,
} from '@/lib/validation'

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

describe('passwordError', () => {
  it('kısa ve 72 byte’ı aşan şifreleri reddeder, geçerliyi kabul eder', () => {
    expect(passwordError('short')).toBe('Password must have at least 8 characters.')
    expect(passwordError('ş'.repeat(37))).toMatch(/at most 72 bytes/)
    expect(passwordError('correct-horse')).toBeUndefined()
  })
})

describe('validateProfile', () => {
  const VALID_PROFILE: ProfileValues = {
    displayName: 'Ada',
    bio: '',
    interests: [{ categoryId: 'a', experienceLevel: 'beginner' }],
  }

  it('geçerli profili kabul eder', () => {
    expect(validateProfile(VALID_PROFILE)).toEqual({})
  })

  it('ad, bio ve ilgi alanı kurallarını uygular', () => {
    expect(validateProfile({ ...VALID_PROFILE, displayName: '   ' }).displayName).toBeDefined()
    expect(validateProfile({ ...VALID_PROFILE, displayName: 'a'.repeat(61) }).displayName).toBeDefined()
    expect(validateProfile({ ...VALID_PROFILE, displayName: 'a'.repeat(60) }).displayName).toBeUndefined()
    expect(validateProfile({ ...VALID_PROFILE, bio: 'x'.repeat(501) }).bio).toBeDefined()
    expect(validateProfile({ ...VALID_PROFILE, bio: 'x'.repeat(500) }).bio).toBeUndefined()
  })

  it('ilgi alanlarında yinelenen kategori, geçersiz seviye ve 20 sınırını reddeder', () => {
    const twice = [
      { categoryId: 'a', experienceLevel: 'beginner' },
      { categoryId: 'a', experienceLevel: 'advanced' },
    ]
    expect(validateProfile({ ...VALID_PROFILE, interests: twice }).interests).toMatch(/only once/)
    expect(
      validateProfile({ ...VALID_PROFILE, interests: [{ categoryId: 'a', experienceLevel: 'expert' }] })
        .interests,
    ).toMatch(/beginner, intermediate or advanced/)
    const many = Array.from({ length: 21 }, (_, i) => ({
      categoryId: String(i),
      experienceLevel: 'beginner',
    }))
    expect(validateProfile({ ...VALID_PROFILE, interests: many }).interests).toMatch(/at most 20/)
  })
})

describe('validateResetPassword', () => {
  it('şifre kurallarını ve eşleşmeyi denetler', () => {
    expect(validateResetPassword({ newPassword: 'short', confirmPassword: 'short' }).newPassword).toBeDefined()
    expect(
      validateResetPassword({ newPassword: 'correct-horse', confirmPassword: 'other-horse' })
        .confirmPassword,
    ).toBe('Passwords do not match.')
    expect(validateResetPassword({ newPassword: 'correct-horse', confirmPassword: 'correct-horse' })).toEqual({})
  })
})

describe('validatePhoto (#167)', () => {
  const file = (type: string, size: number) => new File([new Uint8Array(size)], 'photo', { type })

  it('en fazla 5 MB olan JPEG ve PNG dosyalarını kabul eder', () => {
    expect(validatePhoto(file('image/jpeg', 1024))).toBeNull()
    expect(validatePhoto(file('image/png', 5 * 1024 * 1024))).toBeNull()
  })

  it('başka türü ve 5 MB üstünü reddeder', () => {
    expect(validatePhoto(file('image/gif', 1024))).toBe('Upload a JPEG or PNG image.')
    expect(validatePhoto(file('', 1024))).toBe('Upload a JPEG or PNG image.')
    expect(validatePhoto(file('image/jpeg', 5 * 1024 * 1024 + 1))).toBe('The photo can be at most 5 MB.')
  })
})
