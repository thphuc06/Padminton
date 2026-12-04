import type { Role } from './api/accounts'

// URL paths of the screens (PA3 Section 6.1). Paths stay in English so tests and links are
// stable; everything shown to the user is Vietnamese.
export const PATHS = {
  home: '/', // G-01 Court list
  matches: '/matches', // M-01 Match board
  login: '/login', // P-01 Log in
  register: '/register', // P-01 Sign up
  profile: '/profile', // P-02 Profile
  myBookings: '/my-bookings', // P-04 My bookings
  myMatches: '/my-matches', // M-05 My matches
  admin: '/admin', // A-01 Court management (admin home)
  adminHours: '/admin/hours', // A-03 Operating hours
  adminPrices: '/admin/prices', // A-04 Price rules
  adminSchedule: '/admin/schedule', // A-05 Schedule and external bookings
} as const

const PLAYER_ONLY = [PATHS.profile, PATHS.myBookings, PATHS.myMatches]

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
  if (!next || !next.startsWith('/') || next.startsWith('//') || next.startsWith('/\\')) return null
  if (next === PATHS.login || next === PATHS.register) return null
  return next
}

/** The log-in URL that brings the user back to `path` afterwards. */
export function loginUrl(path: string): string {
  return `${PATHS.login}?next=${encodeURIComponent(path)}`
}
