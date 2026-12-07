import { useEffect, useRef } from 'react'
import { Link, useLocation } from 'react-router'

import { fetchNotifications } from '../api/notifications'
import { useApiData } from '../api/useApiData'
import { useAuth } from '../auth/context'
import { useAutoRefresh } from '../lib/useAutoRefresh'
import { PATHS } from '../routes'
import { BellIcon } from './Icons'

/** Sent by the notifications page after a notification was opened, so the count follows at once. */
export const NOTIFICATIONS_CHANGED = 'padminton:notifications-changed'

/**
 * Header link to the notifications page (F10, FR-52) with the number of unread notifications.
 * Players only; read again on every page change, every minute and after a notification is opened.
 */
export function NotificationBell() {
  const { status, profile, getToken } = useAuth()
  const { pathname } = useLocation()
  const playerId = status === 'signed_in' && profile?.role === 'player' ? profile.id : null
  // One key per player: a reload keeps the last count on screen, so the bell does not flicker.
  const { data, reload } = useApiData<number | null>('bell:' + (playerId ?? ''), async (signal) => {
    if (!playerId) return null
    const token = await getToken()
    if (!token) return null
    return (await fetchNotifications(token, signal)).filter((item) => !item.read_at).length
  })
  useAutoRefresh(reload, playerId !== null)
  const visited = useRef(pathname)
  useEffect(() => {
    if (visited.current === pathname) return // the first load already ran
    visited.current = pathname
    reload()
  }, [pathname, reload])
  useEffect(() => {
    window.addEventListener(NOTIFICATIONS_CHANGED, reload)
    return () => window.removeEventListener(NOTIFICATIONS_CHANGED, reload)
  }, [reload])

  if (!playerId) return null
  const unread = data ?? 0
  const label = data === null
    ? 'Xem thông báo' // not counted yet
    : unread ? `Thông báo: ${unread} chưa đọc` : 'Thông báo: không có thông báo mới'
  return (
    <Link to={PATHS.notifications} className="notification-bell" aria-label={label}>
      <BellIcon />
      {unread > 0 && (
        <span className="notification-bell__count" aria-hidden="true">
          {unread > 9 ? '9+' : unread}
        </span>
      )}
    </Link>
  )
}
