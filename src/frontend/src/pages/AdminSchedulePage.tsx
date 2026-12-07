import { useState } from 'react'
import { useSearchParams } from 'react-router'

import { bookingCode, fetchExternalBookings, type Booking, type ExternalBooking } from '../api/bookings'
import { useApiData } from '../api/useApiData'
import { useAuth } from '../auth/context'
import { BookingCancellationDialog } from '../components/BookingCancellationDialog'
import { DateField } from '../components/DateField'
import { Dialog } from '../components/Dialog'
import { LoadError } from '../components/LoadError'
import { LoadingState } from '../components/LoadingState'
import { dateLabel, formatVnd, isIsoDate, timeOf, venueDateOf, venueToday } from '../lib/format'
import { usePageTitle } from '../lib/usePageTitle'

const SOURCE_NAMES: Record<ExternalBooking['source'], string> = {
  telephone: 'Điện thoại',
  counter: 'Tại quầy',
  other: 'Khác',
}

function timestamp(at: string) {
  return timeOf(at) + ' · ' + dateLabel(venueDateOf(at))
}

export function AdminSchedulePage() {
  usePageTitle('Lịch sân')
  const { getToken, profile } = useAuth()
  const [params, setParams] = useSearchParams()
  const requested = params.get('date')
  const date = isIsoDate(requested) ? requested : null
  const { data, error, loading, reload } = useApiData(
    (profile?.id ?? '') + ':' + (date ?? 'today'),
    async (signal) => fetchExternalBookings(date, await getToken(), signal),
  )
  const [selected, setSelected] = useState<ExternalBooking | null>(null)
  const [confirming, setConfirming] = useState(false)
  const [canceled, setCanceled] = useState<Booking | null>(null)

  function onCanceled(booking: Booking) {
    setSelected(null)
    setConfirming(false)
    setCanceled(booking)
    reload()
  }

  function changeDate(day: string) {
    setSelected(null)
    setConfirming(false)
    setCanceled(null)
    setParams({ date: day }, { replace: true })
  }

  return (
    <section>
      <h1 className="page__title page__title--tight">Lịch sân</h1>
      <p className="muted page__lead">Lịch đặt ngoài · Giờ Việt Nam (UTC+7)</p>
      <div className="external-booking-date">
        <DateField id="external-booking-date" value={data?.date ?? date ?? venueToday()} today={venueToday()} allowPast onChange={changeDate} />
      </div>
      {canceled && <p className="booking-notice booking-notice--success" role="status">Đã hủy lịch đặt {bookingCode(canceled.id)}.</p>}
      {loading && <LoadingState label="Đang tải lịch đặt ngoài…" />}
      {error ? <LoadError error={error} what="lịch đặt ngoài" onRetry={reload} /> : null}
      {data && (data.bookings.length ? (
        <div className="booking-table-wrap">
          <table className="booking-table" aria-label="Lịch đặt ngoài" role="table">
            <thead><tr role="row">
              {['Sân', 'Khung giờ', 'Lịch đặt', 'Nguồn', 'Trạng thái'].map((label) => (
                <th key={label} scope="col" role="columnheader">{label}</th>
              ))}
            </tr></thead>
            <tbody>
              {data.bookings.map((booking) => (
                <tr key={booking.id} role="row">
                  <td role="cell" data-label="Sân">{booking.court_name}</td>
                  <td role="cell" data-label="Khung giờ">{timeOf(booking.start)}–{timeOf(booking.end)}</td>
                  <td role="cell" data-label="Lịch đặt">
                    <button type="button" className="link-button" onClick={() => setSelected(booking)}>
                      {bookingCode(booking.id)} · {booking.customer_name}
                    </button>
                  </td>
                  <td role="cell" data-label="Nguồn">{SOURCE_NAMES[booking.source]}</td>
                  <td role="cell" data-label="Trạng thái">
                    {booking.status === 'canceled' || canceled?.id === booking.id ? 'Đã hủy' : 'Đã xác nhận'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : <p className="card booking-card">Ngày này chưa có lịch đặt ngoài.</p>)}

      {selected && (confirming ? (
        <BookingCancellationDialog
          booking={selected}
          onClose={() => setConfirming(false)}
          onCanceled={onCanceled}
        />
      ) : (
        <Dialog open title={selected.court_name + ' · ' + timeOf(selected.start) + '–' + timeOf(selected.end)} onClose={() => setSelected(null)}>
          <p className="muted">{dateLabel(venueDateOf(selected.start))}</p>
          <dl className="booking-details">
            <div><dt>Mã đặt sân</dt><dd>{bookingCode(selected.id)}</dd></div>
            <div><dt>Khách hàng</dt><dd>{selected.customer_name}</dd></div>
            <div><dt>Liên hệ</dt><dd>{selected.customer_contact ?? '—'}</dd></div>
            <div><dt>Nguồn</dt><dd>{SOURCE_NAMES[selected.source]}</dd></div>
            <div><dt>Giá</dt><dd>{formatVnd(selected.total_price)} · thanh toán tại sân</dd></div>
            <div><dt>Số người</dt><dd>{selected.headcount}</dd></div>
            <div><dt>Người nhập</dt><dd>{selected.entered_by_name} · {timestamp(selected.confirmed_at)}</dd></div>
            <div><dt>Trạng thái</dt><dd>{selected.status === 'canceled' ? 'Đã hủy' : 'Đã xác nhận'}</dd></div>
            {selected.canceled_at && (
              <div><dt>Người hủy</dt><dd>{selected.canceled_by_name} · {timestamp(selected.canceled_at)}</dd></div>
            )}
          </dl>
          {selected.status === 'confirmed' && (
            <p className="muted">
              {selected.can_cancel ? 'Hạn hủy: ' : 'Đã quá hạn hủy: '}
              {timestamp(selected.cancellation_deadline)}.
            </p>
          )}
          <div className="booking-actions cancellation-actions">
            <button type="button" className="button button--ghost" data-autofocus onClick={() => setSelected(null)}>Đóng</button>
            {selected.can_cancel && (
              <button type="button" className="button button--danger" onClick={() => setConfirming(true)}>Hủy lịch đặt</button>
            )}
          </div>
        </Dialog>
      ))}
    </section>
  )
}
