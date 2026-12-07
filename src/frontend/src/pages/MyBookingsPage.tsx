import { useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'

import { bookingCode, fetchMyBookings, type Booking } from '../api/bookings'
import { useApiData } from '../api/useApiData'
import { useAuth } from '../auth/context'
import { BookingCancellationDialog } from '../components/BookingCancellationDialog'
import { LoadError } from '../components/LoadError'
import { LoadingState } from '../components/LoadingState'
import { CheckCircleIcon, BanIcon, LockIcon } from '../components/Icons'
import { dateLabel, formatVnd, timeOf, venueDateOf } from '../lib/format'
import { usePageTitle } from '../lib/usePageTitle'
import { courtUrl, PATHS } from '../routes'

export function MyBookingsPage() {
  usePageTitle('Lịch đặt của tôi')
  const { getToken, profile } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const [confirmedId] = useState(
    () => (location.state as { confirmedId?: number } | null)?.confirmedId,
  )
  useEffect(() => {
    if (location.state) {
      void navigate(location.pathname + location.search, { replace: true, state: null })
    }
  }, [location, navigate])
  const [pastTab, setPast] = useState<boolean | null>(null)
  const linkedRow = useRef<HTMLTableRowElement>(null)
  const [selected, setSelected] = useState<Booking | null>(null)
  const [canceled, setCanceled] = useState<Booking | null>(null)
  const { data, error, loading, reload } = useApiData(profile?.id ?? '', async (signal) =>
    fetchMyBookings(await getToken(), signal),
  )
  const now = Date.parse(data?.server_time ?? '')
  const bookings = (data?.bookings ?? []).map((item) => item.id === canceled?.id ? canceled : item)
  const upcoming = bookings.filter((item) => item.status === 'confirmed' && Date.parse(item.end) > now)
  const linkedId = Number(new URLSearchParams(location.search).get('booking'))
  const linked = bookings.find((booking) => booking.id === linkedId)
  const showHistory = (booking: Booking) => booking.status === 'canceled' || Date.parse(booking.end) <= now
  const past = pastTab ?? (linked ? showHistory(linked) : false)
  const visible = past ? bookings.filter(showHistory) : upcoming
  const visibleTargetId = visible.find((booking) => booking.id === linkedId)?.id
  useEffect(() => {
    if (visibleTargetId !== undefined) linkedRow.current?.focus()
  }, [visibleTargetId])
  const confirmed = bookings.find((item) => item.id === confirmedId && item.status === 'confirmed')

  function onCanceled(booking: Booking) {
    setSelected(null)
    setCanceled(booking)
    setPast(true)
    reload()
  }
  return (
    <section>
      <h1 className="page__title page__title--tight">Lịch đặt của tôi</h1>
      <p className="muted page__lead">Giờ Việt Nam (UTC+7) · thanh toán tại sân</p>
      {loading && <LoadingState label="Đang tải lịch đặt…" />}
      {error ? <LoadError error={error} what="lịch đặt" onRetry={reload} /> : null}
      {data && (
        <>
          {canceled && (
            <p className="booking-notice booking-notice--success" role="status">
              <CheckCircleIcon className="inline-icon" />
              Đã hủy lịch đặt {bookingCode(canceled.id)}.
              {canceled.from_recruitment && ' Trạng thái sân của kèo đã chuyển thành Đã hủy sân.'}
            </p>
          )}
          {confirmed && !canceled && (
            <p className="booking-notice booking-notice--success" role="status">
              <CheckCircleIcon className="inline-icon" />
              Đặt sân thành công: {bookingCode(confirmed.id)} · {confirmed.court_name}, {dateLabel(venueDateOf(confirmed.start))}, {timeOf(confirmed.start)}–{timeOf(confirmed.end)}.
            </p>
          )}
          <div className="tabs tabs--page" aria-label="Lọc lịch đặt">
            <button type="button" className="tabs__tab" aria-pressed={!past} onClick={() => setPast(false)}>Sắp tới ({upcoming.length})</button>
            <button type="button" className="tabs__tab" aria-pressed={past} onClick={() => setPast(true)}>Đã qua &amp; đã hủy</button>
          </div>
          {visible.length ? (
            <div className="booking-table-wrap">
              <table className="booking-table" aria-label="Danh sách lịch đặt" role="table">
                <thead><tr role="row">
                  {['Mã đặt sân', 'Sân', 'Ngày & giờ', 'Giá', 'Số người', 'Hình thức', 'Trạng thái', 'Thao tác'].map((label) =>
                    <th key={label} scope="col" role="columnheader">{label}</th>,
                  )}
                </tr></thead>
                <tbody>
                  {visible.map((item) => (
                    <tr key={item.id} role="row"
                      ref={item.id === linkedId ? linkedRow : undefined}
                      className={item.id === linkedId ? 'booking-notification-target' : undefined}
                      tabIndex={item.id === linkedId ? -1 : undefined}>
                      <td role="cell" data-label="Mã đặt sân"><strong>{bookingCode(item.id)}</strong></td>
                      <td role="cell" data-label="Sân"><Link to={courtUrl(item.court_id, venueDateOf(item.start))}>{item.court_name}</Link></td>
                      <td role="cell" data-label="Ngày & giờ"><span><strong>{dateLabel(venueDateOf(item.start))}</strong><br />{timeOf(item.start)}–{timeOf(item.end)}</span></td>
                      <td role="cell" data-label="Giá">{formatVnd(item.total_price)}</td>
                      <td role="cell" data-label="Số người">{item.headcount}</td>
                      <td role="cell" data-label="Hình thức">{item.from_recruitment ? 'Từ kèo' : 'Đặt trực tiếp'}</td>
                      <td role="cell" data-label="Trạng thái">
                        <span className={'badge booking-status' + (item.status === 'canceled' ? ' badge--off' : '')}>
                          {item.status === 'canceled' ? <><BanIcon className="badge__icon" /> Đã hủy</> : <><LockIcon className="badge__icon" /> Đã xác nhận</>}
                        </span>
                      </td>
                      <td role="cell" data-label="Thao tác">
                        {!past && item.status === 'confirmed' ? (
                          <button
                            type="button" className="link-button"
                            aria-label={'Hủy lịch đặt ' + bookingCode(item.id)}
                            onClick={() => setSelected(item)}
                          >
                            Hủy
                          </button>
                        ) : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="card booking-card">
              <p>{past ? 'Chưa có lịch đã qua hoặc đã hủy.' : 'Bạn chưa có lịch đặt sắp tới.'}</p>
              {!past && <Link to={PATHS.home}>Xem lịch sân</Link>}
            </div>
          )}
        </>
      )}
      {selected && (
        <BookingCancellationDialog
          booking={selected}
          onClose={() => setSelected(null)}
          onCanceled={onCanceled}
        />
      )}
    </section>
  )
}
