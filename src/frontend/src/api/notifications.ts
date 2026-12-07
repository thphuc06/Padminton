import { apiRequest } from './client'

export type NotificationKind = 'request_approved' | 'request_rejected' | 'booking_confirmed'

export type AppNotification = {
  id: number
  kind: NotificationKind
  created_at: string
  read_at: string | null
  post_id: number | null
  post_title: string | null
  group_size: number | null
  booking_id: number | null
  court_name: string
  start: string
  end: string
}

export type HoldWarnings = {
  warnings: { post_id: number; post_title: string; expires_at: string }[]
  server_time: string
}

export function fetchNotifications(token: string, signal: AbortSignal) {
  return apiRequest<AppNotification[]>('/me/notifications', { token, signal })
}

export function openNotification(id: number, token: string) {
  return apiRequest<AppNotification>('/me/notifications/' + id + '/read', { method: 'POST', token })
}

export function fetchHoldWarnings(token: string, signal: AbortSignal) {
  return apiRequest<HoldWarnings>('/me/notifications/hold-warnings', { token, signal })
}
