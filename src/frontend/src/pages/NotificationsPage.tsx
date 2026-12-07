import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'

import { bookingCode } from '../api/bookings'
import { ApiError } from '../api/client'
import {
  fetchNotifications, openNotification, type AppNotification, type NotificationKind,
} from '../api/notifications'
import { useApiData } from '../api/useApiData'
import { useAuth } from '../auth/context'
import { Dialog } from '../components/Dialog'
import { FormMessage } from '../components/Field'
import { CalendarIcon, CheckCircleIcon, CloseIcon } from '../components/Icons'
import { LoadError } from '../components/LoadError'
import { LoadingState } from '../components/LoadingState'
import { NOTIFICATIONS_CHANGED } from '../components/NotificationBell'
import { dateLabel, dateTimeLabel, timeOf, venueDateOf } from '../lib/format'
import { generalMessage } from '../lib/messages'
import { useAutoRefresh } from '../lib/useAutoRefresh'
import { usePageTitle } from '../lib/usePageTitle'
import { matchUrl, PATHS } from '../routes'
import '../components/Notifications.css'

const LABELS: Record<NotificationKind, string> = {
  request_approved: 'Đã duyệt yêu cầu tham gia',
  request_rejected: 'Yêu cầu tham gia bị từ chối',
  booking_confirmed: 'Đã xác nhận đặt sân',
}

const SYMBOLS: Record<NotificationKind, typeof CalendarIcon> = {
  request_approved: CheckCircleIcon,
  request_rejected: CloseIcon,
  booking_confirmed: CalendarIcon,
}

function contextFor(item: AppNotification) {
  if (item.post_title) return item.post_title
  return item.booking_id === null ? item.court_name : `${bookingCode(item.booking_id)} · ${item.court_name}`
}

export function NotificationsPage() {
  const { profile } = useAuth()
  usePageTitle('Thông báo')
  return <NotificationInbox key={profile?.id} />
}

function NotificationInbox() {
  const { getToken, signOut } = useAuth()
  const items = useApiData('my-notifications', async (signal) => {
    const token = await getToken()
    if (!token) throw new ApiError(401, 'unauthorized', 'The session has ended.')
    return fetchNotifications(token, signal)
  })
  const [selected, setSelected] = useState<AppNotification | null>(null)
  const [pending, setPending] = useState(false)
  const [readError, setReadError] = useState('')
  const busy = useRef(false)
  useAutoRefresh(items.reload, selected === null)

  const sessionEnded = items.error instanceof ApiError && items.error.status === 401
  useEffect(() => {
    if (sessionEnded) void signOut()
  }, [sessionEnded, signOut])

  async function open(item: AppNotification) {
    if (busy.current) return
    setSelected(item)
    setReadError('')
    // Opening an already-read notification can use the details from the received list.
    if (item.read_at) return
    busy.current = true
    setPending(true)
    try {
      const token = await getToken()
      if (!token) throw new ApiError(401, 'unauthorized', 'The session has ended.')
      setSelected(await openNotification(item.id, token))
      items.reload()
      window.dispatchEvent(new Event(NOTIFICATIONS_CHANGED))
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) void signOut()
      else setReadError(generalMessage(error))
    } finally {
      setPending(false)
      busy.current = false
    }
  }

  return (
    <section className="page notification-page">
      <h1 className="page__title">Thông báo</h1>
      {(items.loading || sessionEnded) && <LoadingState label="Đang tải thông báo…" />}
      {items.error != null && !sessionEnded && <LoadError error={items.error} what="thông báo" onRetry={items.reload} />}
      {items.data && (items.data.length ? (
        <ul className="card notification-list" aria-label="Thông báo của bạn">
          {items.data.map((item) => (
            <li key={item.id}>
              <NotificationRow item={item} onOpen={() => void open(item)} />
            </li>
          ))}
        </ul>
      ) : <p className="card">Bạn chưa có thông báo nào.</p>)}
      {selected && (
        <Dialog open locked={pending} title={LABELS[selected.kind]} onClose={() => setSelected(null)}>
          <div className="notification-detail">
            {selected.post_title && <strong>{selected.post_title}</strong>}
            {selected.booking_id !== null && <strong>{bookingCode(selected.booking_id)}</strong>}
            <p>{dateLabel(venueDateOf(selected.start))} · {timeOf(selected.start)}–{timeOf(selected.end)} · {selected.court_name}</p>
            {selected.group_size !== null && <p>Nhóm {selected.group_size} người</p>}
            {pending && <p role="status" className="muted">Đang đánh dấu đã đọc…</p>}
            {readError && (
              <FormMessage kind="error">
                {readError}{' '}
                <button className="link-button" type="button" onClick={() => void open(selected)}>Thử lại</button>
              </FormMessage>
            )}
            {!pending && !readError && (
              <div className="notification-actions">
                {selected.post_id !== null && (
                  <Link to={matchUrl(selected.post_id)} className="button button--primary">Xem kèo</Link>
                )}
                {selected.booking_id !== null && (
                  <Link to={PATHS.myBookings + '?booking=' + selected.booking_id} className="button button--primary">Xem lịch đặt</Link>
                )}
              </div>
            )}
          </div>
        </Dialog>
      )}
    </section>
  )
}

function NotificationRow({ item, onOpen }: { item: AppNotification; onOpen: () => void }) {
  const Icon = SYMBOLS[item.kind]
  return (
    <button type="button"
      className={'notification-row' + (item.read_at ? '' : ' notification-row--unread')}
      onClick={onOpen}>
      <span className="notification-row__icon"><Icon /></span>
      <span className="notification-row__content">
        <strong>{LABELS[item.kind]}</strong>
        <span className="muted">{contextFor(item)}</span>
      </span>
      <span className="notification-row__meta">
        <span className="notification-state">{item.read_at ? 'Đã đọc' : 'Chưa đọc'}</span>
        <time className="muted" dateTime={item.created_at}>{dateTimeLabel(item.created_at)}</time>
      </span>
    </button>
  )
}
