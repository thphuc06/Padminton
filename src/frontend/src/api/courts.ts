import { apiRequest } from './client'

// F02 public endpoints (src/backend/app/api/routes/courts.py). No log-in, no token: the schedule
// never contains an owner, a customer name or a contact (BR-16, NFR-15).

export type CourtStatus = 'active' | 'suspended'
export type SlotStatus = 'available' | 'held' | 'booked' | 'unavailable'
export type HeldKind = 'recruitment_hold' | 'soft_lock'
export type UnavailableReason = 'past' | 'suspended'

export type PriceRule = {
  start: string // "17:00", venue time of day
  end: string // "21:00", exclusive
  price: number // VND per slot
}

/** FR-07: address, operating hours and the price list of the facility. */
export type Venue = {
  name: string
  address: string
  opening_time: string // "05:00"
  closing_time: string // "22:00"
  time_zone: string
  slot_minutes: number
  base_price: number
  price_rules: PriceRule[]
}

export type Court = {
  id: number
  name: string
  description: string | null
  status: CourtStatus
}

/** One FR-09 label per slot; times are ISO 8601 with +07:00. */
export type Slot = {
  start: string
  end: string
  price: number
  status: SlotStatus
  held_kind: HeldKind | null
  unavailable_reason: UnavailableReason | null
}

export type CourtSchedule = {
  court: Court
  available_slots: number
  slots: Slot[]
}

export type DaySchedule = {
  date: string // YYYY-MM-DD, venue time
  courts: CourtSchedule[]
}

export function fetchVenue(signal?: AbortSignal): Promise<Venue> {
  return apiRequest<Venue>('/venue', { signal })
}

/** One court (404 not_found when it does not exist). */
export function fetchCourt(courtId: number, signal?: AbortSignal): Promise<Court> {
  return apiRequest<Court>(`/courts/${courtId}`, { signal })
}

/**
 * UC-04: the labelled slots of one court (or of every court) on one day. Without a date the
 * server uses today in Asia/Ho_Chi_Minh by its own clock (NFR-07).
 */
export function fetchSchedule(
  query: { date?: string | null; courtId?: number | null },
  signal?: AbortSignal,
): Promise<DaySchedule> {
  const params = new URLSearchParams()
  if (query.date) params.set('date', query.date)
  if (query.courtId != null) params.set('court_id', String(query.courtId))
  const search = params.toString()
  return apiRequest<DaySchedule>(`/schedule${search ? `?${search}` : ''}`, { signal })
}
