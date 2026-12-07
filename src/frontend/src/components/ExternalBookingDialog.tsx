import { useEffect, useRef, useState, type FormEvent } from 'react'

import { revisedQuote, type BookingQuote, type ExternalBooking } from '../api/bookings'
import { ApiError } from '../api/client'
import { fetchSchedule, type Court } from '../api/courts'
import {
  confirmExternalBooking, releaseExternalBooking, SOURCE_NAMES, startExternalBooking, type ExternalSource,
} from '../api/facility'
import { useApiData } from '../api/useApiData'
import { useAuth } from '../auth/context'
import { dateLabel, formatVnd, isIsoDate, timeOf, venueToday } from '../lib/format'
import { fieldMessages, generalMessage } from '../lib/messages'
import { HEADCOUNT_MAX } from '../lib/validation'
import { Dialog } from './Dialog'
import { FormMessage, SelectField, TextField } from './Field'
import { LoadError } from './LoadError'
import { LoadingState } from './LoadingState'
type Attempt = { operation: string; quote: BookingQuote; receivedAt: number }

function bookingMessage(error: unknown) {
  if (error instanceof ApiError) {
    if (error.code === 'lock_expired') return 'Đã hết thời gian giữ sân. Vui lòng chọn lại khung giờ.'
    if (error.fields.some((field) => field.field === 'customer_name')) return 'Vui lòng nhập tên khách từ 1 đến 100 ký tự.'
    if (error.fields.some((field) => field.field === 'customer_contact')) return 'Thông tin liên hệ tối đa 100 ký tự.'
    const interval = fieldMessages(error.fields)
    if (interval.court_id || interval.start || interval.end) return interval.court_id ?? interval.start ?? interval.end
  }
  return generalMessage(error)
}

export function ExternalBookingDialog({ courts, day, initialCourt, onClose, onChanged, onBooked }: {
  courts: Court[]
  day: string
  initialCourt: number | null
  onClose: () => void
  onChanged: () => void
  onBooked: (booking: ExternalBooking) => void
}) {
  const { getToken } = useAuth()
  const today = venueToday()
  const [date, setDate] = useState(day < today ? today : day)
  const [courtId, setCourtId] = useState(initialCourt ?? courts.find((court) => court.status === 'active')?.id ?? 0)
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [customerName, setCustomerName] = useState('')
  const [contact, setContact] = useState('')
  const [source, setSource] = useState<ExternalSource>('telephone')
  const [headcount, setHeadcount] = useState('4')
  const [attempt, setAttempt] = useState<Attempt | null>(null)
  const [elapsed, setElapsed] = useState(0)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const busy = useRef(false)
  const mounted = useRef(false)
  const activeLock = useRef<{ operation: string; id: number; token: string | null } | null>(null)
  const request = useRef<{ intervalKey: string; operation: string } | null>(null)
  const customerField = useRef<HTMLInputElement>(null)
  const availability = useApiData(date + ':' + courtId, (signal) =>
    courtId ? fetchSchedule({ date, courtId }, signal) : Promise.resolve({ date, courts: [] }),
  )
  const slots = availability.data?.courts[0]?.slots ?? []
  const starts = slots.filter((slot) => slot.status === 'available')
  const startIndex = slots.findIndex((slot) => slot.start === start && slot.status === 'available')
  const endIndex = startIndex < 0 ? -1 : slots.findIndex((slot, i) => i >= startIndex && slot.status !== 'available')
  const endings = startIndex < 0 ? [] : slots.slice(startIndex, endIndex < 0 ? undefined : endIndex)
  const canContinue = endings.some((slot) => slot.end === end) && !availability.refreshing
  const count = Number(headcount)
  const canConfirm = customerName.trim() !== '' && Number.isInteger(count) && count >= 1 && count <= HEADCOUNT_MAX
  const seconds = attempt ? Math.max(0, Math.ceil((Date.parse(attempt.quote.expires_at) -
    Date.parse(attempt.quote.server_time) - elapsed) / 1000)) : 0

  useEffect(() => {
    mounted.current = true
    return () => {
      mounted.current = false
      const lock = activeLock.current
      activeLock.current = null
      if (lock) void releaseExternalBooking(lock.operation, lock.id, lock.token).catch(() => {})
    }
  }, [])

  useEffect(() => {
    if (!attempt) return
    const timer = window.setInterval(() => setElapsed(Date.now() - attempt.receivedAt), 1000)
    return () => window.clearInterval(timer)
  }, [attempt])

  const hasAttempt = attempt !== null
  useEffect(() => {
    if (hasAttempt) customerField.current?.focus()
  }, [hasAttempt])

  function resetSelection() {
    setStart('')
    setEnd('')
    setError('')
  }

  async function acquire(event: FormEvent) {
    event.preventDefault()
    if (!canContinue || busy.current) return
    busy.current = true
    setPending(true)
    setError('')
    const intervalKey = [courtId, start, end].join('|')
    const operation = request.current?.intervalKey === intervalKey ? request.current.operation : crypto.randomUUID()
    request.current = { intervalKey, operation }
    try {
      const token = await getToken()
      const quote = await startExternalBooking(operation, { courtId, start, end }, token)
      if (!mounted.current) {
        await releaseExternalBooking(operation, quote.lock_id, token)
        return
      }
      activeLock.current = { operation, id: quote.lock_id, token }
      setElapsed(0)
      setAttempt({ operation, quote, receivedAt: Date.now() })
      onChanged()
    } catch (failure) {
      if (!mounted.current) return
      setError(bookingMessage(failure))
      if (failure instanceof ApiError && failure.status > 0 && failure.status < 500) {
        request.current = null
        availability.reload()
        onChanged()
      }
    } finally {
      busy.current = false
      if (mounted.current) setPending(false)
    }
  }

  async function close(back = false) {
    if (busy.current) return
    if (!attempt) {
      onClose()
      return
    }
    busy.current = true
    setPending(true)
    setError('')
    try {
      await releaseExternalBooking(attempt.operation, attempt.quote.lock_id, await getToken())
      activeLock.current = null
      request.current = null
      setAttempt(null)
      onChanged()
      if (back) {
        resetSelection()
        availability.reload()
      } else {
        onClose()
      }
    } catch (failure) {
      setError(bookingMessage(failure))
    } finally {
      busy.current = false
      setPending(false)
    }
  }

  async function confirm(event: FormEvent) {
    event.preventDefault()
    if (!attempt || !canConfirm || busy.current) return
    busy.current = true
    setPending(true)
    setError('')
    try {
      const booking = await confirmExternalBooking(attempt.quote, attempt.operation, {
        customer_name: customerName.trim(),
        customer_contact: contact.trim() || null,
        headcount: count,
        source,
      }, await getToken())
      activeLock.current = null
      if (mounted.current) onBooked(booking)
    } catch (failure) {
      if (!mounted.current) return
      const revised = failure instanceof ApiError ? revisedQuote(failure) : undefined
      if (revised) {
        setAttempt({ ...attempt, quote: { ...attempt.quote, ...revised } })
        setError('Giá đã thay đổi. Kiểm tra tổng tiền mới rồi xác nhận lại.')
      } else {
        setError(bookingMessage(failure))
        onChanged()
      }
    } finally {
      busy.current = false
      if (mounted.current) setPending(false)
    }
  }

  return (
    <Dialog open wide locked={pending} title="Thêm lịch đặt cho khách" onClose={() => void close()}>
      <p className="muted">Dành cho khách đặt qua điện thoại, tại quầy hoặc kênh khác.</p>
      {attempt ? (
        <form className="admin-form" onSubmit={confirm}>
          <p className="booking-summary-line">{attempt.quote.court_name} · {dateLabel(date)} · {timeOf(start)}–{timeOf(end)}</p>
          <div className="admin-form-grid">
            <TextField id="customer-name" ref={customerField} label="Tên khách" required maxLength={100}
              value={customerName} onChange={(e) => setCustomerName(e.target.value)} disabled={pending} />
            <TextField id="customer-contact" label="Liên hệ (không bắt buộc)" maxLength={100}
              hint="Chỉ quản trị viên thấy" value={contact} onChange={(e) => setContact(e.target.value)} disabled={pending} />
            <SelectField id="booking-source" label="Nguồn" required value={source}
              onChange={(e) => setSource(e.target.value as ExternalSource)} disabled={pending}>
              {(['telephone', 'counter', 'other'] as const).map((item) =>
                <option value={item} key={item}>{SOURCE_NAMES[item]}</option>,
              )}
            </SelectField>
            <TextField id="external-headcount" label="Số người" required type="number" min={1} max={HEADCOUNT_MAX} step={1}
              value={headcount} onChange={(e) => setHeadcount(e.target.value)} disabled={pending} />
          </div>
          <div className="booking-notice booking-notice--info">
            <strong>Tổng tiền {formatVnd(attempt.quote.total)}</strong> · Thanh toán tại sân
            <br />Giữ sân đến {timeOf(attempt.quote.expires_at)} · {seconds > 0 ? 'còn ' + Math.ceil(seconds / 60) + ' phút' : 'đã hết thời gian giữ'}
          </div>
          {error && <FormMessage kind="error">{error}</FormMessage>}
          <div className="booking-actions">
            <button type="button" className="button button--ghost" onClick={() => void close(true)} disabled={pending}>Đổi khung giờ</button>
            <button type="button" className="button button--ghost" onClick={() => void close()} disabled={pending}>Hủy</button>
            <button type="submit" className="button button--primary" disabled={pending || !canConfirm}>
              {pending ? 'Đang xử lý…' : 'Xác nhận đặt sân'}
            </button>
          </div>
        </form>
      ) : (
        <form className="admin-form" onSubmit={acquire}>
          <div className="admin-form-grid">
            <SelectField id="external-court" label="Sân" required data-autofocus value={courtId} disabled={pending}
              onChange={(e) => { setCourtId(Number(e.target.value)); resetSelection() }}>
              <option value={0}>Chọn sân</option>
              {courts.map((court) => <option key={court.id} value={court.id} disabled={court.status !== 'active'}>{court.name}</option>)}
            </SelectField>
            <TextField id="external-date" label="Ngày" type="date" required min={today} value={date} disabled={pending}
              onChange={(e) => { if (isIsoDate(e.target.value)) { setDate(e.target.value); resetSelection() } }} />
            <SelectField id="external-start" label="Giờ bắt đầu" required value={start} disabled={pending || !starts.length}
              onChange={(e) => { setStart(e.target.value); setEnd(''); setError('') }}>
              <option value="">Chọn giờ bắt đầu</option>
              {starts.map((slot) => <option value={slot.start} key={slot.start}>{timeOf(slot.start)}</option>)}
            </SelectField>
            <SelectField id="external-end" label="Giờ kết thúc" required value={end} disabled={pending || !endings.length}
              onChange={(e) => { setEnd(e.target.value); setError('') }}>
              <option value="">Chọn giờ kết thúc</option>
              {endings.map((slot) => <option value={slot.end} key={slot.end}>{timeOf(slot.end)}</option>)}
            </SelectField>
          </div>
          {availability.loading && <LoadingState label="Đang kiểm tra giờ trống…" />}
          {availability.error != null && <LoadError error={availability.error} what="giờ trống" onRetry={availability.reload} />}
          {courtId > 0 && availability.data && !starts.length && <p className="muted">Sân không còn khung giờ trống trong ngày này.</p>}
          {error && <FormMessage kind="error">{error}</FormMessage>}
          <div className="booking-actions">
            <button type="button" className="button button--ghost" onClick={() => void close()} disabled={pending}>Hủy</button>
            <button type="submit" className="button button--primary" disabled={pending || !canContinue}>Tiếp tục</button>
          </div>
        </form>
      )}
    </Dialog>
  )
}
