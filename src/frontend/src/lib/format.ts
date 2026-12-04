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

/** "LN" for "Lan Nguyễn": first letters of the first and last words. */
export function initials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean)
  if (words.length === 0) return '?'
  const first = words[0][0]
  const last = words.length > 1 ? words[words.length - 1][0] : ''
  return (first + last).toLocaleUpperCase('vi-VN')
}
