import type { SelectedInterval } from '../routes'
import type { Booking, BookingQuote, ExternalBooking } from './bookings'
import { apiRequest } from './client'
import type { Court, DaySchedule, PriceRule, Venue } from './courts'

export type CourtSettings = { venue: Venue; courts: Court[]; upcoming: Record<number, number> }
export type CourtInput = Pick<Court, 'name' | 'description' | 'status'>
export type HoursInput = Pick<Venue, 'opening_time' | 'closing_time'>
export type PricesInput = { base_price: number; price_rules: PriceRule[] }
export type ExternalSource = ExternalBooking['source']
export type BookingSource = ExternalSource | 'web'

export type ScheduleEntry = {
  id: number
  court_id: number
  kind: 'booking' | 'temporary_hold' | 'soft_lock'
  status: 'active' | 'canceled'
  start: string
  end: string
  expires_at: string | null
  owner_name: string
  source: BookingSource | null
  customer_name: string | null
  headcount: number | null
  total_price: number | null
}

export type FacilitySchedule = DaySchedule & { entries: ScheduleEntry[] }
export type AdminBooking = Booking & {
  source: BookingSource
  customer_name: string | null
  customer_contact: string | null
  entered_by_name: string
  canceled_by_name: string | null
  owner_phone: string | null
}
export type ExternalCustomer = {
  customer_name: string
  customer_contact: string | null
  source: ExternalSource
  headcount: number
}

export const SOURCE_NAMES: Record<BookingSource, string> = {
  web: 'Đặt trên web',
  telephone: 'Điện thoại',
  counter: 'Tại quầy',
  other: 'Khác',
}

export function fetchCourtSettings(token: string | null, signal: AbortSignal) {
  return apiRequest<CourtSettings>('/admin/court-settings', { token, signal })
}

export function saveCourt(id: number | null, body: CourtInput, token: string | null) {
  return apiRequest<Court>(id === null ? '/admin/courts' : '/admin/courts/' + id, {
    method: id === null ? 'POST' : 'PUT', token, body,
  })
}

export function saveHours(body: HoursInput, token: string | null) {
  return apiRequest<Venue>('/admin/hours', { method: 'PUT', token, body })
}

export function savePrices(body: PricesInput, token: string | null) {
  return apiRequest<Venue>('/admin/prices', { method: 'PUT', token, body })
}

export function fetchFacilitySchedule(date: string | null, courtId: number | null, token: string | null, signal: AbortSignal) {
  const query = new URLSearchParams()
  if (date) query.set('date', date)
  if (courtId !== null) query.set('court_id', String(courtId))
  return apiRequest<FacilitySchedule>('/admin/schedule?' + query, { token, signal })
}

export function fetchAdminBooking(id: number, token: string | null, signal: AbortSignal) {
  return apiRequest<AdminBooking>('/admin/bookings/' + id, { token, signal })
}

export function startExternalBooking(operationId: string, interval: SelectedInterval, token: string | null) {
  return apiRequest<BookingQuote>('/admin/booking-attempts/' + operationId, {
    method: 'PUT', token,
    body: { court_id: interval.courtId, start: interval.start, end: interval.end },
  })
}

export function confirmExternalBooking(quote: BookingQuote, operationId: string, customer: ExternalCustomer, token: string | null) {
  return apiRequest<ExternalBooking>('/admin/booking-attempts/' + quote.lock_id + '/confirm', {
    method: 'POST', token,
    body: { operation_id: operationId, accepted_total: quote.total, ...customer },
  })
}

export function releaseExternalBooking(operationId: string, lockId: number, token: string | null) {
  return apiRequest<void>('/admin/booking-attempts/' + operationId + '/' + lockId, { method: 'DELETE', token })
}
