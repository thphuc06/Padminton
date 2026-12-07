import { useEffect, useRef, useState } from 'react'

import { bookingCode, cancelBooking, fetchBooking, type Booking } from '../api/bookings'
import { ApiError } from '../api/client'
import { useApiData } from '../api/useApiData'
import { useAuth } from '../auth/context'
import { shortDateLabel, timeOf, venueDateOf } from '../lib/format'
import { CANCELLATION_RULE } from '../lib/policy'
import { Dialog } from './Dialog'
import { InfoIcon } from './Icons'

export function BookingCancellationDialog({ booking, onClose, onCanceled }: {
  booking: Booking
  onClose: () => void
  onCanceled: (booking: Booking) => void
}) {
  const { getToken } = useAuth()
  const details = useApiData(String(booking.id), async (signal) =>
    fetchBooking(booking.id, await getToken(), signal),
  )
  const current = details.data ?? booking
  const [pending, setPending] = useState(false)
  const [deadlineRejected, setDeadlineRejected] = useState(false)
  const [saveError, setSaveError] = useState(false)
  const busy = useRef(false)
  const keep = useRef<HTMLButtonElement>(null)
  const canceled = current.status === 'canceled'
  const passed = deadlineRejected || (!canceled && !!details.data && !current.can_cancel)
  const unavailable = canceled || passed
  const deadline = timeOf(current.cancellation_deadline) + ' ' + shortDateLabel(venueDateOf(current.cancellation_deadline))

  useEffect(() => {
    if (unavailable) keep.current?.focus()
  }, [unavailable])

  async function confirm() {
    if (busy.current || unavailable || !details.data?.can_cancel) return
    busy.current = true
    setPending(true)
    setSaveError(false)
    try {
      onCanceled(await cancelBooking(booking.id, await getToken()))
    } catch (error) {
      if (error instanceof ApiError && error.code === 'cancellation_deadline_passed') {
        setDeadlineRejected(true)
      } else {
        setSaveError(true)
      }
    } finally {
      busy.current = false
      setPending(false)
    }
  }

  function close() {
    if (canceled) onCanceled(current)
    else onClose()
  }

  return (
    <Dialog
      open
      title={unavailable ? 'Không thể hủy lịch đặt này' : 'Hủy lịch đặt này?'}
      onClose={close}
      locked={pending}
    >
      <p className="booking-summary-line">
        {bookingCode(current.id)} · {current.court_name} · {shortDateLabel(venueDateOf(current.start))} · {timeOf(current.start)}–{timeOf(current.end)}
      </p>
      {canceled ? (
        <p className="booking-notice booking-notice--info" role="status">
          <InfoIcon className="inline-icon" /> Lịch đặt này đã được hủy.
        </p>
      ) : passed ? (
        <p className="booking-notice booking-notice--warning" role="alert">
          <InfoIcon className="inline-icon" />
          Đã quá hạn hủy. Bạn chỉ có thể hủy đến {deadline}. Lịch đặt vẫn được giữ nguyên.
        </p>
      ) : (
        <p className="booking-notice booking-notice--info">
          <InfoIcon className="inline-icon" />
          Bạn có thể hủy đến {deadline} ({CANCELLATION_RULE}). Sau khi hủy, khung giờ sẽ được trả lại.
        </p>
      )}
      {details.loading && <p className="field__hint" role="status">Đang kiểm tra hạn hủy…</p>}
      {details.error ? (
        <div className="booking-actions" role="alert">
          <span>Không tải được thông tin lịch đặt.</span>
          <button type="button" className="link-button" onClick={details.reload}>Thử lại</button>
        </div>
      ) : null}
      {saveError && (
        <p className="booking-notice booking-notice--warning" role="alert">
          Chưa nhận được kết quả hủy. Bạn có thể thử lại hoặc kiểm tra trạng thái lịch đặt.
        </p>
      )}
      <div className="booking-actions cancellation-actions">
        <button
          type="button" className="button button--ghost" data-autofocus
          ref={keep} onClick={close} disabled={pending}
        >
          {unavailable ? 'Đã hiểu' : 'Giữ lịch đặt'}
        </button>
        <button
          type="button" className="button button--danger" onClick={() => void confirm()}
          disabled={pending || unavailable || !details.data?.can_cancel}
        >
          {pending ? 'Đang hủy…' : 'Hủy lịch đặt'}
        </button>
      </div>
    </Dialog>
  )
}
