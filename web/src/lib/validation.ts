// Backend'in kayıt kurallarının (app/schemas/auth.py) istemci tarafı karşılığı.
// Sunucu yine de doğrular; buradaki amaç, kullanıcıya isteği göndermeden önce geri bildirim vermek.

export const MIN_PASSWORD_LENGTH = 8
export const MAX_PASSWORD_BYTES = 72
export const MAX_NAME_LENGTH = 60

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

export interface RegisterValues {
  name: string
  email: string
  password: string
  isAdult: boolean
  privacyNoticeAccepted: boolean
}

export interface LoginValues {
  email: string
  password: string
}

export type FormErrors<T> = Partial<Record<keyof T, string>>

function emailError(email: string): string | undefined {
  return EMAIL_PATTERN.test(email.trim()) ? undefined : 'Enter a valid email address.'
}

/** Kayıt ve şifre sıfırlamada aynı şifre kuralları (en az 8 karakter, en fazla 72 byte). */
export function passwordError(password: string): string | undefined {
  if (password.length < MIN_PASSWORD_LENGTH) {
    return `Password must have at least ${MIN_PASSWORD_LENGTH} characters.`
  }
  if (new TextEncoder().encode(password).length > MAX_PASSWORD_BYTES) {
    // bcrypt en fazla 72 byte okur; ş, ğ, ü gibi harfler 2 byte sayılır.
    return `Password must be at most ${MAX_PASSWORD_BYTES} bytes long. Letters such as ş, ğ or ü count as 2 bytes, so choose a shorter password.`
  }
  return undefined
}

export function validateRegister(values: RegisterValues): FormErrors<RegisterValues> {
  const errors: FormErrors<RegisterValues> = {}
  const name = values.name.trim()
  if (name.length === 0) errors.name = 'Enter your name.'
  else if (name.length > MAX_NAME_LENGTH) {
    errors.name = `Name must be at most ${MAX_NAME_LENGTH} characters.`
  }

  const email = emailError(values.email)
  if (email) errors.email = email

  const password = passwordError(values.password)
  if (password) errors.password = password

  if (!values.isAdult) errors.isAdult = 'You must be at least 18 years old to join GetIn.'
  if (!values.privacyNoticeAccepted) {
    errors.privacyNoticeAccepted = 'You must accept the privacy notice to create an account.'
  }
  return errors
}

export function validateLogin(values: LoginValues): FormErrors<LoginValues> {
  const errors: FormErrors<LoginValues> = {}
  const email = emailError(values.email)
  if (email) errors.email = email
  if (values.password.length === 0) errors.password = 'Enter your password.'
  return errors
}

export const MAX_BIO_LENGTH = 500
export const MAX_INTERESTS = 20

export interface ProfileValues {
  displayName: string
  bio: string
  interests: { categoryId: string; experienceLevel: string }[]
}

export type ProfileErrors = FormErrors<ProfileValues>

const LEVELS = ['beginner', 'intermediate', 'advanced']

/** `PATCH /users/me` kurallarının (app/schemas/user.py) istemci tarafı karşılığı. */
export function validateProfile(values: ProfileValues): ProfileErrors {
  const errors: ProfileErrors = {}
  const name = values.displayName.trim()
  if (name.length === 0) errors.displayName = 'Enter your display name.'
  else if (name.length > MAX_NAME_LENGTH) {
    errors.displayName = `Display name must be at most ${MAX_NAME_LENGTH} characters.`
  }

  if (values.bio.trim().length > MAX_BIO_LENGTH) {
    errors.bio = `Bio must be at most ${MAX_BIO_LENGTH} characters.`
  }

  const ids = values.interests.map((interest) => interest.categoryId)
  if (values.interests.length > MAX_INTERESTS) {
    errors.interests = `You can add at most ${MAX_INTERESTS} interests.`
  } else if (values.interests.some((interest) => !interest.categoryId)) {
    errors.interests = 'Choose a category for every interest.'
  } else if (new Set(ids).size !== ids.length) {
    errors.interests = 'Each category can be chosen only once.'
  } else if (values.interests.some((interest) => !LEVELS.includes(interest.experienceLevel))) {
    errors.interests = 'Choose beginner, intermediate or advanced for every interest.'
  }
  return errors
}

/** Profil fotoğrafı sınırları (#167, app/services/photo_service.py). */
export const PHOTO_TYPES = ['image/jpeg', 'image/png']
export const PHOTO_MAX_BYTES = 5 * 1024 * 1024

/** Seçilen dosyanın istemci tarafı kontrolü; mesajlar backend'inkilerle aynı. Gerçek tür sunucuda doğrulanır. */
export function validatePhoto(file: File): string | null {
  if (!PHOTO_TYPES.includes(file.type)) return 'Upload a JPEG or PNG image.'
  if (file.size > PHOTO_MAX_BYTES) return 'The photo can be at most 5 MB.'
  return null
}

export interface ResetPasswordValues {
  newPassword: string
  confirmPassword: string
}

export function validateResetPassword(values: ResetPasswordValues): FormErrors<ResetPasswordValues> {
  const errors: FormErrors<ResetPasswordValues> = {}
  const password = passwordError(values.newPassword)
  if (password) errors.newPassword = password
  else if (values.confirmPassword !== values.newPassword) {
    errors.confirmPassword = 'Passwords do not match.'
  }
  return errors
}

export function validateForgotPassword(email: string): FormErrors<{ email: string }> {
  const error = emailError(email)
  return error ? { email: error } : {}
}

export function validateStudentEmail(email: string): FormErrors<{ email: string }> {
  const error = emailError(email)
  return error ? { email: error } : {}
}
