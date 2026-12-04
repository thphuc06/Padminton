// Display helpers. Times are shown in the venue time zone (BR-02); the browser clock is used for
// display only (NFR-07).

const VENUE_TIME_ZONE = 'Asia/Ho_Chi_Minh'

/** "10/2026" for the "Tham gia từ …" line of P-02. */
export function monthYear(iso: string): string {
  // Built from parts: the vi-VN pattern would give "tháng 10, 2026" instead of "10/2026".
  const parts = new Intl.DateTimeFormat('en-GB', {
    month: '2-digit',
    year: 'numeric',
    timeZone: VENUE_TIME_ZONE,
  }).formatToParts(new Date(iso))
  const part = (type: string) => parts.find((p) => p.type === type)?.value ?? ''
  return `${part('month')}/${part('year')}`
}

const VND = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 0 })

/** "120.000 đ" (BR-02: integer VND). */
export function formatVnd(amount: number): string {
  return `${VND.format(amount)} đ`
}

const TIME = new Intl.DateTimeFormat('en-GB', {
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
  timeZone: VENUE_TIME_ZONE,
})

/** "18:00" for an ISO instant, in the venue time zone whatever the browser's zone is. */
export function timeOf(iso: string): string {
  return TIME.format(new Date(iso))
}

const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/

/** A real calendar date written YYYY-MM-DD (rejects 2026-02-30 and other typos in the URL). */
export function isIsoDate(value: string | null | undefined): value is string {
  if (!value || !ISO_DATE.test(value)) return false
  const [year, month, day] = value.split('-').map(Number)
  const date = new Date(Date.UTC(year, month - 1, day))
  return date.getUTCFullYear() === year && date.getUTCMonth() === month - 1 && date.getUTCDate() === day
}

const VENUE_DATE = new Intl.DateTimeFormat('en-CA', {
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  timeZone: VENUE_TIME_ZONE,
})

/**
 * Today's date at the venue (YYYY-MM-DD), from the browser clock. Used only to pre-fill the date
 * picker; every slot label comes from the server clock (NFR-07).
 */
export function venueToday(): string {
  return VENUE_DATE.format(new Date())
}

/** The venue date (YYYY-MM-DD) of an ISO instant, whatever the browser's time zone is. */
export function venueDateOf(iso: string): string {
  return VENUE_DATE.format(new Date(iso))
}

/** The calendar date `days` after an ISO date (negative goes back). */
export function addDays(isoDate: string, days: number): string {
  const [year, month, day] = isoDate.split('-').map(Number)
  return new Date(Date.UTC(year, month - 1, day + days)).toISOString().slice(0, 10)
}

const WEEKDAY_SHORT = ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7']
const WEEKDAY_LONG = ['Chủ nhật', 'Thứ Hai', 'Thứ Ba', 'Thứ Tư', 'Thứ Năm', 'Thứ Sáu', 'Thứ Bảy']

function dateParts(isoDate: string) {
  const [year, month, day] = isoDate.split('-')
  const weekday = new Date(`${isoDate}T00:00:00Z`).getUTCDay()
  return { year, month, day, weekday }
}

/** "T6 04/12/2026" (date picker and headings of G-01/G-02). */
export function dateLabel(isoDate: string): string {
  const { year, month, day, weekday } = dateParts(isoDate)
  return `${WEEKDAY_SHORT[weekday]} ${day}/${month}/${year}`
}

/** "T6 04/12" (selection summary of G-02). */
export function shortDateLabel(isoDate: string): string {
  const { month, day, weekday } = dateParts(isoDate)
  return `${WEEKDAY_SHORT[weekday]} ${day}/${month}`
}

/** "Thứ Sáu, 04/12/2026" (accessible names, where abbreviations read badly). */
export function longDateLabel(isoDate: string): string {
  const { year, month, day, weekday } = dateParts(isoDate)
  return `${WEEKDAY_LONG[weekday]}, ${day}/${month}/${year}`
}

/** "13:00, T6 04/12/2026" for an ISO instant (hold deadlines, F06). */
export function dateTimeLabel(iso: string): string {
  return `${timeOf(iso)}, ${dateLabel(venueDateOf(iso))}`
}

/** "LN" for "Lan Nguyễn": first letters of the first and last words. */
export function initials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean)
  if (words.length === 0) return '?'
  const first = words[0][0]
  const last = words.length > 1 ? words[words.length - 1][0] : ''
  return (first + last).toLocaleUpperCase('vi-VN')
}
