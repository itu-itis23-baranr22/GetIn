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

export function validateRegister(values: RegisterValues): FormErrors<RegisterValues> {
  const errors: FormErrors<RegisterValues> = {}
  const name = values.name.trim()
  if (name.length === 0) errors.name = 'Enter your name.'
  else if (name.length > MAX_NAME_LENGTH) {
    errors.name = `Name must be at most ${MAX_NAME_LENGTH} characters.`
  }

  const email = emailError(values.email)
  if (email) errors.email = email

  if (values.password.length < MIN_PASSWORD_LENGTH) {
    errors.password = `Password must have at least ${MIN_PASSWORD_LENGTH} characters.`
  } else if (new TextEncoder().encode(values.password).length > MAX_PASSWORD_BYTES) {
    // bcrypt en fazla 72 byte okur; ş, ğ, ü gibi harfler 2 byte sayılır.
    errors.password = `Password must be at most ${MAX_PASSWORD_BYTES} bytes long. Letters such as ş, ğ or ü count as 2 bytes, so choose a shorter password.`
  }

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
