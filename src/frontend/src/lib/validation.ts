// Client-side checks for instant feedback. They mirror src/backend/app/domain/account.py, which
// stays the authority: the server validates again and its field codes are shown the same way.

export const DISPLAY_NAME_MAX = 50
export const PHONE_MAX = 20
const EMAIL_MAX = 254
const PASSWORD_MIN = 8
const PASSWORD_MAX_BYTES = 72

const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/
const LETTER = /[A-Za-z]/
const DIGIT = /[0-9]/

export type FieldCodes = Record<string, string>

export function emailCode(value: string): string | null {
  const email = value.trim()
  if (!email) return 'required'
  if (email.length > EMAIL_MAX || !EMAIL.test(email)) return 'invalid_format'
  return null
}

export function passwordCode(value: string): string | null {
  if (!value) return 'required'
  if (value.length < PASSWORD_MIN) return 'too_short'
  if (!LETTER.test(value) || !DIGIT.test(value)) return 'letters_and_digits_required'
  if (new TextEncoder().encode(value).length > PASSWORD_MAX_BYTES) return 'too_long'
  return null
}

export function displayNameCode(value: string): string | null {
  const name = value.trim()
  if (!name) return 'required'
  if (name.length > DISPLAY_NAME_MAX) return 'too_long'
  return null
}

export function phoneCode(value: string): string | null {
  const phone = value.trim()
  if (!phone) return 'required'
  if (phone.length > PHONE_MAX) return 'too_long'
  return null
}

export function skillCode(value: number | null): string | null {
  if (value === null) return 'required'
  return Number.isInteger(value) && value >= 1 && value <= 5 ? null : 'out_of_range'
}

/** Drop the fields without an error. */
export function compact(codes: Record<string, string | null>): FieldCodes {
  return Object.fromEntries(Object.entries(codes).filter(([, code]) => code !== null)) as FieldCodes
}
