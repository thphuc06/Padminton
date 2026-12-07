import { useEffect } from 'react'
import { Link, useLocation } from 'react-router'

import { fetchHoldWarnings, type HoldWarnings } from '../api/notifications'
import { useApiData } from '../api/useApiData'
import { useAuth } from '../auth/context'
import { dateTimeLabel } from '../lib/format'
import { useAutoRefresh } from '../lib/useAutoRefresh'
import { myMatchUrl } from '../routes'
import { ClockIcon } from './Icons'
import './Notifications.css'

export function HoldExpiryWarnings() {
  const { status, profile, getToken } = useAuth()
  const { pathname } = useLocation()
  const playerId = status === 'signed_in' && profile?.role === 'player' ? profile.id : null
  const { data, loadedAt, reload } = useApiData<HoldWarnings | null>(
    (playerId ?? '') + ':' + pathname,
    async (signal) => {
      if (!playerId) return null
      const token = await getToken()
      return token ? fetchHoldWarnings(token, signal) : null
    },
  )
  useAutoRefresh(reload, playerId !== null)

  useEffect(() => {
    const first = data?.warnings[0]
    if (!data || !first || loadedAt === null) return
    const delay = Date.parse(first.expires_at) - Date.parse(data.server_time) + loadedAt - Date.now()
    const timer = window.setTimeout(reload, Math.max(0, delay))
    return () => window.clearTimeout(timer)
  }, [data, loadedAt, reload])

  if (!playerId || !data?.warnings.length) return null
  return (
    <aside className="hold-warnings" aria-label="Cảnh báo giữ sân">
      <ul>
        {data.warnings.map((warning) => (
          <li key={warning.post_id}>
            <ClockIcon className="inline-icon" />
            <div>
              <p><strong>Sân giữ sắp hết hạn</strong></p>
              <p><Link to={myMatchUrl(warning.post_id)}>{warning.post_title}</Link> · Hết hạn lúc {dateTimeLabel(warning.expires_at)}</p>
            </div>
          </li>
        ))}
      </ul>
    </aside>
  )
}
