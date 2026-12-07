import type { Slot, Venue } from '../api/courts'
import { timeOf } from './format'

// Display helpers for G-01 and G-02 (FR-07, FR-24, BR-05). The server is the
// authority for every price: these only describe the list it returned.

export function venueAddress(venue: Venue): string {
  // Earlier seeds included a note in the address itself.
  return venue.address.replace(/ \(fictional address\)$/, '')
}

function minutes(hhmm: string): number {
  const [hours, mins] = hhmm.split(':').map(Number)
  return hours * 60 + mins
}

function hhmm(total: number): string {
  return `${String(Math.floor(total / 60)).padStart(2, '0')}:${String(total % 60).padStart(2, '0')}`
}

export type PriceRow = {
  kind: 'base' | 'peak'
  price: number
  /** Periods of the day, e.g. ["05:00–17:00", "21:00–22:00"], within operating hours. */
  periods: string[]
}

/**
 * The price list as shown on G-02: the base price over every part of the opening hours that no
 * peak rule covers, then one row per peak price. Rules outside the opening hours are dropped.
 */
export function priceRows(venue: Venue): PriceRow[] {
  const opening = minutes(venue.opening_time)
  const closing = minutes(venue.closing_time)
  const peaks = venue.price_rules
    .map((rule) => ({
      start: Math.max(minutes(rule.start), opening),
      end: Math.min(minutes(rule.end), closing),
      price: rule.price,
    }))
    .filter((rule) => rule.start < rule.end)
    .sort((a, b) => a.start - b.start)

  const basePeriods: string[] = []
  let cursor = opening
  for (const rule of peaks) {
    if (rule.start > cursor) basePeriods.push(`${hhmm(cursor)}–${hhmm(rule.start)}`)
    cursor = Math.max(cursor, rule.end)
  }
  if (cursor < closing) basePeriods.push(`${hhmm(cursor)}–${hhmm(closing)}`)

  const rows: PriceRow[] = []
  if (basePeriods.length > 0) rows.push({ kind: 'base', price: venue.base_price, periods: basePeriods })
  const byPrice = new Map<number, string[]>()
  for (const rule of peaks) {
    byPrice.set(rule.price, [...(byPrice.get(rule.price) ?? []), `${hhmm(rule.start)}–${hhmm(rule.end)}`])
  }
  for (const [price, periods] of byPrice) rows.push({ kind: 'peak', price, periods })
  return rows
}

/** Lowest and highest slot price within the opening hours (the "120.000–150.000 đ" of G-01). */
export function priceRange(venue: Venue): { min: number; max: number } {
  const prices = priceRows(venue).map((row) => row.price)
  if (prices.length === 0) return { min: venue.base_price, max: venue.base_price }
  return { min: Math.min(...prices), max: Math.max(...prices) }
}

/** "giờ" for the 60-minute slots of Table 5.3a, otherwise "khung 30 phút" and the like. */
export function slotUnit(venue: Venue): string {
  return venue.slot_minutes === 60 ? 'giờ' : `khung ${venue.slot_minutes} phút`
}

// --- Part of the day (the "Buổi" filter of G-01) -----------------------------------------------

export type DayPart = 'all' | 'morning' | 'afternoon' | 'evening'

export const DAY_PARTS: ReadonlyArray<{ value: DayPart; label: string; from: number; to: number }> = [
  { value: 'all', label: 'Cả ngày', from: 0, to: 24 * 60 },
  { value: 'morning', label: 'Sáng', from: 0, to: 12 * 60 },
  { value: 'afternoon', label: 'Chiều', from: 12 * 60, to: 17 * 60 },
  { value: 'evening', label: 'Tối', from: 17 * 60, to: 24 * 60 },
]

export function isDayPart(value: string | null): value is DayPart {
  return DAY_PARTS.some((part) => part.value === value)
}

/** "Tối (17:00–22:00)": the part of the day, clipped to the opening hours. */
export function dayPartLabel(part: DayPart, venue: Venue | null): string {
  const spec = DAY_PARTS.find((p) => p.value === part) ?? DAY_PARTS[0]
  if (!venue) return spec.label
  const from = Math.max(spec.from, minutes(venue.opening_time))
  const to = Math.min(spec.to, minutes(venue.closing_time))
  if (from >= to) return `${spec.label} (đóng cửa)`
  return `${spec.label} (${hhmm(from)}–${hhmm(to)})`
}

/** Whether a slot starts in this part of the day (venue time). */
export function inDayPart(slot: Slot, part: DayPart): boolean {
  const spec = DAY_PARTS.find((p) => p.value === part) ?? DAY_PARTS[0]
  const start = minutes(timeOf(slot.start))
  return start >= spec.from && start < spec.to
}
