import { useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router'

import { bookingCode, type Booking, type ExternalBooking } from '../api/bookings'
import type { CourtSchedule, Slot } from '../api/courts'
import {
  fetchAdminBooking, fetchCourtSettings, fetchFacilitySchedule, SOURCE_NAMES, type ScheduleEntry,
} from '../api/facility'
import { useApiData } from '../api/useApiData'
import { useAuth } from '../auth/context'
import { BookingCancellationDialog } from '../components/BookingCancellationDialog'
import { DateField } from '../components/DateField'
import { Dialog } from '../components/Dialog'
import { ExternalBookingDialog } from '../components/ExternalBookingDialog'
import { FormMessage, SelectField } from '../components/Field'
import { LoadError } from '../components/LoadError'
import { LoadingState } from '../components/LoadingState'
import { dateLabel, dateTimeLabel, formatVnd, isIsoDate, timeOf, venueDateOf, venueToday } from '../lib/format'
import { useAutoRefresh } from '../lib/useAutoRefresh'
import { usePageTitle } from '../lib/usePageTitle'

const SLOT_LABELS: Record<Slot['status'], string> = {
  available: 'Trống', booked: 'Đã đặt', held: 'Đang giữ', unavailable: 'Tạm ngưng / đã qua',
}

function entryName(entry: ScheduleEntry) {
  return entry.customer_name ?? entry.owner_name
}

function entryType(entry: ScheduleEntry) {
  if (entry.source) return SOURCE_NAMES[entry.source]
  return entry.kind === 'temporary_hold' ? 'Giữ cho kèo' : 'Giữ tạm để đặt'
}

export function AdminSchedulePage() {
  usePageTitle('Lịch sân')
  const { getToken, profile } = useAuth()
  const [params, setParams] = useSearchParams()
  const requested = params.get('date')
  const date = isIsoDate(requested) ? requested : null
  const requestedCourt = Number(params.get('court'))
  const courtId = Number.isSafeInteger(requestedCourt) && requestedCourt > 0 ? requestedCourt : null
  const settings = useApiData(profile?.id ?? '', async (signal) => fetchCourtSettings(await getToken(), signal))
  const { data, error, loading, reload } = useApiData(
    [profile?.id, date, courtId].join(':'),
    async (signal) => fetchFacilitySchedule(date, courtId, await getToken(), signal),
  )
  const [adding, setAdding] = useState(false)
  const [selected, setSelected] = useState<number | null>(null)
  const [notice, setNotice] = useState('')
  const day = date ?? data?.date ?? venueToday()
  useAutoRefresh(reload, !adding && selected === null)

  function changeFilter(newDate: string, newCourt: number | null) {
    setParams(newCourt === null ? { date: newDate } : { date: newDate, court: String(newCourt) }, { replace: true })
    setNotice('')
  }

  function booked(booking: ExternalBooking) {
    setAdding(false)
    setSelected(booking.id)
    changeFilter(venueDateOf(booking.start), courtId === null ? null : booking.court_id)
    setNotice('Đã tạo lịch đặt ' + bookingCode(booking.id) + '.')
    reload()
  }

  function canceled(booking: Booking) {
    setSelected(null)
    setNotice('Đã hủy lịch đặt ' + bookingCode(booking.id) + '.')
    reload()
  }

  return (
    <section>
      <div className="admin-heading">
        <div>
          <h1 className="page__title page__title--tight">Lịch sân</h1>
          <p className="muted page__lead">Lịch đặt và giữ sân · Giờ Việt Nam (UTC+7)</p>
        </div>
        <button className="button button--primary" type="button" disabled={!settings.data?.courts.some((court) => court.status === 'active')}
          onClick={() => setAdding(true)}>Thêm lịch đặt</button>
      </div>
      <div className="admin-schedule-filters">
        <DateField id="admin-schedule-date" value={day} today={venueToday()} allowPast onChange={(value) => changeFilter(value, courtId)} />
        <SelectField id="admin-schedule-court" label="Sân" value={courtId ?? ''} disabled={!settings.data}
          onChange={(e) => changeFilter(day, Number(e.target.value) || null)}>
          <option value="">Tất cả các sân</option>
          {settings.data?.courts.map((court) => <option key={court.id} value={court.id}>{court.name}</option>)}
        </SelectField>
      </div>
      {notice && <FormMessage kind="success">{notice}</FormMessage>}
      {loading && <LoadingState label="Đang tải lịch sân…" />}
      {settings.error != null && <LoadError error={settings.error} what="danh sách sân" onRetry={settings.reload} />}
      {error != null && <LoadError error={error} what="lịch sân" onRetry={reload} />}
      {data && <>
        <div className="admin-legend" aria-label="Chú thích trạng thái">
          {Object.entries(SLOT_LABELS).map(([status, label]) => <span key={status} className={'admin-tag admin-tag--' + status}>{label}</span>)}
        </div>
        <ScheduleGrid courts={data.courts} entries={data.entries} onSelect={setSelected} />
        {data.entries.length ? <section className="admin-records" aria-label="Chi tiết lịch trong ngày">
          {data.courts.map(({ court }) => {
            const entries = data.entries.filter((entry) => entry.court_id === court.id)
            return entries.length > 0 && <div className="admin-record-group" key={court.id}>
              <h2 className="admin-group-title">{court.name}</h2>
              <div className="booking-table-wrap">
                <table className="booking-table" role="table" aria-label={'Lịch ' + court.name}>
                  <thead><tr role="row">
                    {['Khung giờ', 'Lịch đặt / người giữ', 'Nguồn / loại giữ', 'Số người', 'Tổng tiền', 'Trạng thái'].map((label) =>
                      <th key={label} scope="col" role="columnheader">{label}</th>,
                    )}
                  </tr></thead>
                  <tbody>{entries.map((entry) => (
                    <tr key={entry.id} role="row">
                      <td role="cell" data-label="Khung giờ">{timeOf(entry.start)}–{timeOf(entry.end)}</td>
                      <td role="cell" data-label="Lịch đặt / người giữ">{entry.kind === 'booking'
                        ? <button className="link-button" type="button" onClick={() => setSelected(entry.id)}>{bookingCode(entry.id)} · {entryName(entry)}</button>
                        : entry.owner_name}
                      </td>
                      <td role="cell" data-label="Nguồn / loại giữ">{entryType(entry)}</td>
                      <td role="cell" data-label="Số người">{entry.headcount ?? '—'}</td>
                      <td role="cell" data-label="Tổng tiền">{entry.total_price === null ? '—' : formatVnd(entry.total_price)}</td>
                      <td role="cell" data-label="Trạng thái">{entry.expires_at
                        ? 'Giữ đến ' + dateTimeLabel(entry.expires_at)
                        : entry.status === 'canceled' ? 'Đã hủy' : 'Đã xác nhận'}
                      </td>
                    </tr>
                  ))}</tbody>
                </table>
              </div>
            </div>
          })}
        </section> : <p className="card admin-empty">Không có lịch đặt hoặc lượt giữ sân cho ngày và sân đã chọn.</p>}
      </>}
      {adding && settings.data && <ExternalBookingDialog courts={settings.data.courts} day={day} initialCourt={courtId}
        onBooked={booked} onChanged={reload} onClose={() => setAdding(false)} />}
      {selected !== null && <BookingDetails key={selected} id={selected} onClose={() => setSelected(null)} onCanceled={canceled} />}
    </section>
  )
}

function ScheduleGrid({ courts, entries, onSelect }: {
  courts: CourtSchedule[]
  entries: ScheduleEntry[]
  onSelect: (id: number) => void
}) {
  const scroller = useRef<HTMLDivElement>(null)
  // Which sides still hide hours, so the frame can fade that edge (the grid scrolls sideways).
  const [hidden, setHidden] = useState({ left: false, right: false })
  useEffect(() => {
    const element = scroller.current
    if (!element) return
    const measure = () => setHidden({
      left: element.scrollLeft > 1,
      right: element.scrollLeft + element.clientWidth < element.scrollWidth - 1,
    })
    measure()
    element.addEventListener('scroll', measure, { passive: true })
    const observer = new ResizeObserver(measure)
    observer.observe(element)
    if (element.firstElementChild) observer.observe(element.firstElementChild) // the table
    return () => {
      element.removeEventListener('scroll', measure)
      observer.disconnect()
    }
  }, [courts.length])
  if (!courts.length) return null
  const slots = courts[0].slots
  return (
    <div className={'admin-grid-frame' + (hidden.left ? ' admin-grid-frame--left' : '') + (hidden.right ? ' admin-grid-frame--right' : '')}>
      <div ref={scroller} className="admin-grid-scroll" tabIndex={0} role="region" aria-label="Lưới giờ theo sân, có thể cuộn ngang">
        <table className="admin-grid" style={{ minWidth: (5.5 + slots.length * 3) + 'rem' }}>
          <colgroup><col className="admin-grid__court-col" /><col span={slots.length} /></colgroup>
          <thead><tr><th scope="col">Sân</th>{slots.map((slot) => <th key={slot.start} scope="col">{timeOf(slot.start)}</th>)}</tr></thead>
          <tbody>{courts.map(({ court, slots: row }) => {
            const active = entries.filter((entry) => entry.court_id === court.id && entry.status === 'active')
            const cells = []
            for (let index = 0; index < row.length;) {
              const slot = row[index]
              const entry = active.find((item) => item.start < slot.end && item.end > slot.start)
              let span = 1
              if (entry) {
                while (index + span < row.length && row[index + span].start < entry.end) span++
              }
              cells.push(
                <td key={slot.start} colSpan={span} className={'admin-grid__slot admin-grid__slot--' + slot.status}>
                  {entry?.kind === 'booking' ? (
                    <button type="button" onClick={() => onSelect(entry.id)} className="admin-grid__event"
                      aria-label={bookingCode(entry.id) + ' · ' + entryName(entry) + ' · ' + timeOf(entry.start) + '–' + timeOf(entry.end)}>
                      <strong>{entryName(entry)}</strong><span>{entryType(entry)}</span>
                    </button>
                  ) : entry ? (
                    <div className="admin-grid__event">
                      <strong>{entryName(entry)}</strong><span>{entryType(entry)}</span>
                    </div>
                  ) : <span className="visually-hidden">{SLOT_LABELS[slot.status]}</span>}
                </td>,
              )
              index += span
            }
            return <tr key={court.id}><th scope="row">{court.name}{court.status === 'suspended' && <small>Tạm ngưng</small>}</th>{cells}</tr>
          })}</tbody>
        </table>
      </div>
    </div>
  )
}

function BookingDetails({ id, onClose, onCanceled }: {
  id: number
  onClose: () => void
  onCanceled: (booking: Booking) => void
}) {
  const { getToken } = useAuth()
  const details = useApiData(String(id), async (signal) => fetchAdminBooking(id, await getToken(), signal))
  const [confirming, setConfirming] = useState(false)
  const booking = details.data
  if (booking && confirming) return (
    <BookingCancellationDialog booking={booking} onClose={() => { setConfirming(false); details.reload() }} onCanceled={onCanceled} />
  )

  return (
    <Dialog open title={booking ? booking.court_name + ' · ' + timeOf(booking.start) + '–' + timeOf(booking.end) : 'Chi tiết lịch đặt'} onClose={onClose}>
      {details.loading && <LoadingState label="Đang tải chi tiết lịch đặt…" />}
      {details.error != null && <LoadError error={details.error} what="chi tiết lịch đặt" onRetry={details.reload} />}
      {booking && <>
        <p className="muted">{dateLabel(venueDateOf(booking.start))}</p>
        <dl className="booking-details">
          <div><dt>Mã đặt sân</dt><dd>{bookingCode(booking.id)}</dd></div>
          <div><dt>{booking.source === 'web' ? 'Người đặt' : 'Khách hàng'}</dt><dd>{booking.customer_name ?? booking.entered_by_name}</dd></div>
          <div><dt>Liên hệ</dt><dd>{booking.owner_phone ?? booking.customer_contact ?? '—'}</dd></div>
          <div><dt>Nguồn</dt><dd>{SOURCE_NAMES[booking.source]}</dd></div>
          <div><dt>Giá</dt><dd>{formatVnd(booking.total_price)} · Thanh toán tại sân</dd></div>
          <div><dt>Số người</dt><dd>{booking.headcount}</dd></div>
          {booking.source !== 'web' && <div><dt>Người nhập</dt><dd>{booking.entered_by_name} · {dateTimeLabel(booking.confirmed_at)}</dd></div>}
          <div><dt>Trạng thái</dt><dd>{booking.status === 'canceled' ? 'Đã hủy' : 'Đã xác nhận'}</dd></div>
          {booking.source !== 'web' && booking.canceled_at && <div><dt>Người hủy</dt><dd>{booking.canceled_by_name} · {dateTimeLabel(booking.canceled_at)}</dd></div>}
        </dl>
        {booking.source !== 'web' && booking.status === 'confirmed' && <p className="muted">
          {booking.can_cancel ? 'Hạn hủy ' : 'Đã quá hạn hủy '}{dateTimeLabel(booking.cancellation_deadline)}.
        </p>}
        <div className="booking-actions cancellation-actions">
          <button type="button" className="button button--ghost" onClick={onClose}>Đóng</button>
          {booking.can_cancel && <button type="button" className="button button--danger" onClick={() => setConfirming(true)}>Hủy lịch đặt</button>}
        </div>
      </>}
    </Dialog>
  )
}
