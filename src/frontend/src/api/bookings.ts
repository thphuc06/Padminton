import type { SelectedInterval } from '../routes'
import { apiRequest } from './client'

export type QuotePrice = { total: number; slot_prices: number[]; peak_slots: boolean[] }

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

export function bookingCode(id: number): string {
  return '#B-' + id
}
