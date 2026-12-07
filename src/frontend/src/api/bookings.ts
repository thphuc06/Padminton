import type { SelectedInterval } from '../routes'
import { ApiError, apiRequest } from './client'

export type QuotePrice = { total: number; slot_prices: number[]; peak_slots: boolean[] }

export function revisedQuote(error: ApiError): QuotePrice | undefined {
  const quote = error.details?.quote
  if (error.code !== 'price_changed' || !quote || typeof quote !== 'object') return undefined
  const { total, slot_prices, peak_slots } = quote as Partial<QuotePrice>
  if (
    typeof total === 'number' && Array.isArray(slot_prices) && slot_prices.length > 0 &&
    slot_prices.every((price) => typeof price === 'number') &&
    Array.isArray(peak_slots) && peak_slots.length === slot_prices.length &&
    peak_slots.every((peak) => typeof peak === 'boolean')
  ) {
    return { total, slot_prices, peak_slots }
  }
}

export type BookingQuote = QuotePrice & {
  lock_id: number
  court_name: string
  start: string
  end: string
  expires_at: string
  cancellation_deadline: string
  server_time: string
}

export type Booking = {
  id: number
  court_id: number
  court_name: string
  start: string
  end: string
  headcount: number
  total_price: number
  status: 'confirmed' | 'canceled'
  from_recruitment: boolean
  confirmed_at: string
  canceled_at: string | null
  canceled_by: string | null
  cancellation_deadline: string
  can_cancel: boolean
}

export function startBooking(
  operationId: string, interval: SelectedInterval, token: string | null, signal: AbortSignal,
) {
  return apiRequest<BookingQuote>('/booking-attempts/' + operationId, {
    method: 'PUT', token, signal,
    body: { court_id: interval.courtId, start: interval.start, end: interval.end },
  })
}

export function confirmBooking(
  lockId: number, operationId: string, headcount: number, total: number, token: string | null,
) {
  return apiRequest<Booking>('/booking-attempts/' + lockId + '/confirm', {
    method: 'POST', token,
    body: { operation_id: operationId, headcount, accepted_total: total },
  })
}

export function releaseBooking(lockId: number, operationId: string, token: string | null) {
  return apiRequest<void>('/booking-attempts/' + operationId + '/' + lockId, { method: 'DELETE', token })
}

export function fetchMyBookings(token: string | null, signal: AbortSignal) {
  return apiRequest<{ bookings: Booking[]; server_time: string }>('/bookings/me', { token, signal })
}

export type ExternalBooking = Booking & {
  source: 'telephone' | 'counter' | 'other'
  customer_name: string
  customer_contact: string | null
  entered_by_name: string
  canceled_by_name: string | null
}

export function fetchExternalBookings(day: string | null, token: string | null, signal: AbortSignal) {
  const search = day ? '?date=' + encodeURIComponent(day) : ''
  return apiRequest<{ date: string; bookings: ExternalBooking[] }>('/bookings/external' + search, { token, signal })
}

export function fetchBooking(id: number, token: string | null, signal: AbortSignal) {
  return apiRequest<Booking>('/bookings/' + id, { token, signal })
}

export function cancelBooking(id: number, token: string | null) {
  return apiRequest<Booking>('/bookings/' + id + '/cancel', { method: 'POST', token })
}

export function bookingCode(id: number): string {
  return '#B-' + id
}

/** F09, UC-15 step 1: the current quote of a post's hold, with p prefilled as h + q (FR-47). */
export type HoldQuote = QuotePrice & {
  post_id: number
  court_id: number
  court_name: string
  start: string
  end: string
  min_headcount: number // h + q (BR-18)
  hold_expires_at: string
  cancellation_deadline: string
  server_time: string
}

export function fetchHoldQuote(postId: number, token: string, signal: AbortSignal) {
  return apiRequest<HoldQuote>('/posts/' + postId + '/booking-quote', { token, signal })
}

/** F09, UC-15: replace the hold with one linked booking; a repeated call returns the same one. */
export function convertHold(
  quote: HoldQuote, headcount: number, acceptedTotal: number, token: string,
) {
  return apiRequest<Booking>('/posts/' + quote.post_id + '/booking', {
    method: 'POST',
    token,
    body: {
      court_id: quote.court_id,
      start: quote.start,
      end: quote.end,
      headcount,
      accepted_total: acceptedTotal,
    },
  })
}
