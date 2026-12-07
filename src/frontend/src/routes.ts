import type { Role } from './api/accounts'
import { timeOf, venueDateOf } from './lib/format'

// URL paths of the screens (PA3 Section 6.1). Paths stay in English so tests and links are
// stable; everything shown to the user is Vietnamese.
export const PATHS = {
  home: '/', // G-01 Court list
  court: '/courts/:courtId', // G-02 Court details (use courtUrl)
  newBooking: '/bookings/new', // P-03 Confirm booking (F03), opened from G-02 (use bookingUrl)
  matches: '/matches', // M-01 Match board
  newMatch: '/matches/new', // M-03 Create a match (F06), opened from G-02 (use newMatchUrl)
  match: '/matches/:postId', // M-02 Match details (F07; use matchUrl)
  login: '/login', // P-01 Log in
  register: '/register', // P-01 Sign up
  profile: '/profile', // P-02 Profile
  myBookings: '/my-bookings', // P-04 My bookings
  notifications: '/notifications', // UC-16
  myMatches: '/my-matches', // M-05 My matches
  myMatch: '/my-matches/:postId', // M-04 Host – manage match (use myMatchUrl)
  admin: '/admin', // A-01 Court management (admin home)
  adminHours: '/admin/hours', // A-03 Operating hours
  adminPrices: '/admin/prices', // A-04 Price rules
  adminSchedule: '/admin/schedule', // A-05 Schedule and external bookings
} as const

const PLAYER_ONLY = [
  PATHS.profile, PATHS.myBookings, PATHS.notifications, PATHS.myMatches, PATHS.newBooking, PATHS.newMatch,
]

/** Where a user lands after log-in when no earlier page applies (UC-02 step 5). */
export function homeFor(role: Role): string {
  return role === 'admin' ? PATHS.admin : PATHS.home
}

/** Whether a role may open a path; used to honour UC-02 A1 only when access is permitted. */
export function canOpen(path: string, role: Role): boolean {
  const pathname = path.split(/[?#]/)[0]
  if (pathname === PATHS.admin || pathname.startsWith(`${PATHS.admin}/`)) return role === 'admin'
  if (PLAYER_ONLY.some((p) => pathname === p || pathname.startsWith(`${p}/`))) return role === 'player'
  return true
}

/** Accept only same-site paths as a return target (no open redirect to another site). */
export function safeNext(next: string | null): string | null {
  if (!next || !next.startsWith('/') || next.startsWith('//')) return null
  // Browsers drop tabs and newlines and read "\" as "/", so such a path can lead to another site.
  if (/[\\\p{Cc}]/u.test(next)) return null
  if (next === PATHS.login || next === PATHS.register) return null
  return next
}

/** The log-in URL that brings the user back to `path` afterwards. */
export function loginUrl(path: string): string {
  return `${PATHS.login}?next=${encodeURIComponent(path)}`
}

/** The registration URL that, after log-in, brings the user back to `path`. */
export function registerUrl(path: string): string {
  return `${PATHS.register}?next=${encodeURIComponent(path)}`
}

/** G-02 of one court, optionally on a date (YYYY-MM-DD, venue time). */
export function courtUrl(courtId: number, date?: string | null): string {
  const path = `/courts/${courtId}`
  return date ? `${path}?date=${date}` : path
}

/**
 * The interval chosen on G-02 (one court, consecutive slots, [start, end) as ISO instants with
 * +07:00, exactly as GET /schedule returned them). P-03 (F03) and M-03 (F06) read it with
 * readInterval; the server checks it again (UC-14), so the URL is never trusted.
 */
export type SelectedInterval = { courtId: number; start: string; end: string }

function intervalSearch(interval: SelectedInterval): string {
  const params = new URLSearchParams({
    court_id: String(interval.courtId),
    start: interval.start,
    end: interval.end,
  })
  return `?${params.toString()}`
}

/** UC-05 "Đặt sân ngay": P-03 for the selected interval. */
export function bookingUrl(interval: SelectedInterval): string {
  return `${PATHS.newBooking}${intervalSearch(interval)}`
}

/** UC-08 "Tạo kèo": M-03 for the selected interval. */
export function newMatchUrl(interval: SelectedInterval): string {
  return `${PATHS.newMatch}${intervalSearch(interval)}`
}

/** An id written in a URL: digits only ("1e2", "0x10" or "1.0" are not ids), at least 1. */
function parseId(value: string | null | undefined): number | null {
  if (!value || !/^\d+$/.test(value)) return null
  const id = Number(value)
  return Number.isSafeInteger(id) && id >= 1 ? id : null
}

/** A court id written in a URL (G-02, P-03, M-03). */
export function parseCourtId(value: string | null | undefined): number | null {
  return parseId(value)
}

/** A recruitment post id written in a URL (M-02, M-04). */
export function parsePostId(value: string | null | undefined): number | null {
  return parseId(value)
}

/** M-02 of one post: public details (F07 view; F08 join request). */
export function matchUrl(postId: number): string {
  return `${PATHS.matches}/${postId}`
}

/** M-04 of one post: the host manages it (F06 edit; F08 requests and F09 confirmation later). */
export function myMatchUrl(postId: number): string {
  return `${PATHS.myMatches}/${postId}`
}

/**
 * G-02 with this interval selected again (?date=&from=&to=, times in the venue time zone), so a
 * player who must choose another interval starts from the same court and day.
 */
export function courtSelectionUrl(interval: SelectedInterval): string {
  const params = new URLSearchParams({
    date: venueDateOf(interval.start),
    from: timeOf(interval.start),
    to: timeOf(interval.end),
  })
  return `${courtUrl(interval.courtId)}?${params.toString()}`
}

/** The interval handed over by bookingUrl / newMatchUrl, or null when the URL is incomplete. */
export function readInterval(params: URLSearchParams): SelectedInterval | null {
  const courtId = parseCourtId(params.get('court_id'))
  const start = params.get('start')
  const end = params.get('end')
  if (courtId === null || !start || !end) return null
  if (Number.isNaN(Date.parse(start)) || Number.isNaN(Date.parse(end)) || Date.parse(start) >= Date.parse(end)) {
    return null
  }
  return { courtId, start, end }
}
