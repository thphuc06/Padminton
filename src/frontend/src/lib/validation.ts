import type { PostFieldValues } from '../api/posts'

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

// --- Recruitment posts (F06): mirror src/backend/app/domain/recruitment.py --------------------

export const TITLE_MAX = 100 // FR-30
export const DESCRIPTION_MAX = 500 // FR-30
export const HEADCOUNT_MAX = 32_767 // smallint columns; the SRS sets no business maximum
export const MAX_IMAGES = 3 // BR-17
export const MAX_IMAGE_BYTES = 5_242_880 // BR-17, NFR-03: 5 MB
export const IMAGE_TYPES = ['image/jpeg', 'image/png'] as const

/** Characters as PostgreSQL counts them (code points, not UTF-16 units). */
export function charCount(value: string): number {
  return [...value].length
}

function hasControlCharacters(value: string, allowed = ''): boolean {
  return [...value].some((char) => /\p{Cc}/u.test(char) && !allowed.includes(char))
}

export function titleCode(value: string): string | null {
  const title = value.trim()
  if (!title) return 'required'
  if (charCount(title) > TITLE_MAX) return 'too_long'
  if (hasControlCharacters(title)) return 'invalid_characters' // one line of text
  return null
}

/**
 * A multi-line value as the server stores it: multipart/form-data sends a line break as CR LF,
 * and the server turns CR LF and CR into LF, so a line break is one character (FR-30).
 */
export function normalizeLineBreaks(value: string): string {
  return value.replace(/\r\n|\r/g, '\n')
}

/** Length of a description as the server counts it (stripped, a line break is one character). */
export function descriptionLength(value: string): number {
  return charCount(normalizeLineBreaks(value).trim())
}

export function descriptionCode(value: string): string | null {
  const description = normalizeLineBreaks(value).trim()
  if (charCount(description) > DESCRIPTION_MAX) return 'too_long'
  if (hasControlCharacters(description, '\n\t')) return 'invalid_characters'
  return null
}

/** h and a (BR-10): whole numbers from 1. */
export function headcountCode(value: string): string | null {
  const text = value.trim()
  if (!text) return 'required'
  if (!/^\d+$/.test(text)) return 'out_of_range'
  const number = Number(text)
  return number >= 1 && number <= HEADCOUNT_MAX ? null : 'out_of_range'
}

/** Both ends of the accepted skill range (BR-13): the lower one cannot be above the upper one. */
export function skillRangeCodes(low: string, high: string): { skill_min: string | null; skill_max: string | null } {
  const lowCode = skillCode(low ? Number(low) : null)
  const highCode = skillCode(high ? Number(high) : null)
  if (!lowCode && !highCode && Number(low) > Number(high)) {
    return { skill_min: 'above_skill_max', skill_max: null }
  }
  return { skill_min: lowCode, skill_max: highCode }
}

/**
 * N = h + a must fit a smallint too: a linked booking stores h + q with q <= a (BR-18). Reported
 * on a, as the server does; null while h or a is itself invalid.
 */
export function headcountTotalCode(hostGroup: string, places: string): string | null {
  if (headcountCode(hostGroup) || headcountCode(places)) return null
  return Number(hostGroup) + Number(places) > HEADCOUNT_MAX ? 'total_out_of_range' : null
}

/** Every field of a post at once, as the server reports them (AC-27, UC-18 E2). */
export function postFieldCodes(values: PostFieldValues): FieldCodes {
  const skill = skillRangeCodes(values.skill_min, values.skill_max)
  return compact({
    title: titleCode(values.title),
    description: descriptionCode(values.description),
    skill_min: skill.skill_min,
    skill_max: skill.skill_max,
    host_group_headcount: headcountCode(values.host_group_headcount),
    additional_places:
      headcountCode(values.additional_places) ??
      headcountTotalCode(values.host_group_headcount, values.additional_places),
  })
}

/**
 * One image file (NFR-03). The browser's type comes from the file name; the server reads the
 * bytes, so a renamed file is still refused there (415).
 */
export function imageCode(file: File): string | null {
  if (!(IMAGE_TYPES as readonly string[]).includes(file.type) || file.size === 0) return 'unsupported_image_type'
  if (file.size > MAX_IMAGE_BYTES) return 'image_too_large'
  return null
}

/**
 * Add chosen files to the new images of a post that keeps `kept` stored images. Files of the
 * wrong type or size are left out, as are files beyond the third image; `code` reports the
 * first reason (NFR-03: nothing invalid is ever sent).
 */
export function addImages(
  current: readonly File[],
  incoming: readonly File[],
  kept: number,
): { files: File[]; code: string | null } {
  const files = [...current]
  let code: string | null = null
  for (const file of incoming) {
    const fileCode = imageCode(file)
    if (fileCode) {
      code ??= fileCode
    } else if (kept + files.length >= MAX_IMAGES) {
      code ??= 'too_many'
    } else {
      files.push(file)
    }
  }
  return { files, code }
}

/** Drop the fields without an error. */
export function compact(codes: Record<string, string | null>): FieldCodes {
  return Object.fromEntries(Object.entries(codes).filter(([, code]) => code !== null)) as FieldCodes
}

// --- Join requests (F08): mirror src/backend/app/domain/join_request.py ----------------------

export const JOIN_MESSAGE_MAX = 200 // FR-39, AC-38

/** Length of a join-request message as the server counts it: a line break is one character. */
export function joinMessageLength(value: string): number {
  return charCount(normalizeLineBreaks(value))
}
