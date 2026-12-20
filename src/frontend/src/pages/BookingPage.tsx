import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router'

import { confirmBooking, releaseBooking, revisedQuote, startBooking, type BookingQuote, type QuotePrice } from '../api/bookings'
import { ApiError } from '../api/client'
import { useApiData } from '../api/useApiData'
import { useAuth } from '../auth/context'
import { Dialog } from '../components/Dialog'
import { TextField } from '../components/Field'
import { CalendarIcon, ChevronRightIcon, ClockIcon, CourtIcon, InfoIcon, TagIcon } from '../components/Icons'
import { LoadError } from '../components/LoadError'
import { LoadingState } from '../components/LoadingState'
import { formatVnd, longDateLabel, timeOf, venueDateOf } from '../lib/format'
import { fieldMessage, generalMessage } from '../lib/messages'
import { CANCELLATION_RULE } from '../lib/policy'
import { usePageTitle } from '../lib/usePageTitle'
import { HEADCOUNT_MAX } from '../lib/validation'
import { courtUrl, PATHS, readInterval, type SelectedInterval } from '../routes'

const UUID = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i
const EXPIRED = 'Phiên giữ chỗ đã hết hạn. Vui lòng chọn lại khung giờ.'

function failureMessage(error: unknown): string {
  if (error instanceof ApiError) {
    const field = error.fields.find(({ field }) => ['court_id', 'start', 'end'].includes(field))
    if (field) return fieldMessage(field.field, field.code)
    if (error.code === 'interval_taken') return generalMessage(error)
    if (error.code === 'lock_expired') return EXPIRED
    if (error.status === 403) return 'Bạn không có quyền sử dụng phiên giữ chỗ này.'
    if (error.status === 404) return 'Không tìm thấy sân hoặc phiên giữ chỗ.'
    if (error.status === 409) return 'Khung giờ này đã được đặt, được giữ trước hoặc phiên đặt đã kết thúc.'
  }
  return 'Không nhận được kết quả từ máy chủ. Hãy kiểm tra Lịch đặt của tôi trước khi thử lại.'
}

export function BookingPage() {
  usePageTitle('Xác nhận đặt sân')
  const [params] = useSearchParams()
  const { profile } = useAuth()
  const [newOperationId] = useState(() => crypto.randomUUID())
  const interval = readInterval(params)
  const operationId = params.get('operation')
  if (!interval) {
    return <section><h1 className="page__title">Xác nhận đặt sân</h1><Link to={PATHS.home}>Chọn sân và khung giờ</Link></section>
  }
  if (!operationId || !UUID.test(operationId)) {
    const next = new URLSearchParams(params)
    next.set('operation', newOperationId)
    return <Navigate to={PATHS.newBooking + '?' + next.toString()} replace />
  }
  const key = [profile?.id, operationId, interval.courtId, interval.start, interval.end].join(':')
  return <BookingAttempt key={key} interval={interval} operationId={operationId} />
}

function BookingAttempt({ interval, operationId }: { interval: SelectedInterval; operationId: string }) {
  const { getToken, signOut } = useAuth()
  const { data, loading, error, loadedAt, reload, refreshing } = useApiData(
    operationId,
    async (signal) => startBooking(operationId, interval, await getToken(), signal),
  )
  const back = courtUrl(interval.courtId, venueDateOf(interval.start))
  const sessionEnded = error instanceof ApiError && error.status === 401
  useEffect(() => {
    if (sessionEnded) void signOut()
  }, [sessionEnded, signOut])

  if (sessionEnded) return <LoadingState label="Đang chuyển đến trang đăng nhập…" />

  return (
    <section>
      <nav className="breadcrumb" aria-label="Đường dẫn">
        <ol>
          <li><Link to={PATHS.home}>Sân</Link></li>
          <li><ChevronRightIcon className="breadcrumb__sep" /><Link to={back}>{data?.court_name ?? 'Lịch sân'}</Link></li>
          <li aria-current="page"><ChevronRightIcon className="breadcrumb__sep" /> Đặt sân ngay</li>
        </ol>
      </nav>
      <h1 className="page__title">Xác nhận đặt sân</h1>
      {loading || refreshing ? <LoadingState label="Đang giữ khung giờ…" /> : null}
      {!refreshing && error instanceof ApiError && error.status > 0 && error.status < 500 && (
        <BookingFailure error={error} interval={interval} back={back} />
      )}
      {!refreshing && error && (!(error instanceof ApiError) || error.status === 0 || error.status >= 500) ? (
        <LoadError error={error} what="phiên giữ chỗ" onRetry={reload} />
      ) : null}
      {!refreshing && data && loadedAt !== null && (
        <BookingForm quote={data} loadedAt={loadedAt} operationId={operationId} interval={interval} back={back} />
      )}
    </section>
  )
}

function BookingFailure({ error, interval, back, courtName }: {
  error: unknown; interval: SelectedInterval; back: string; courtName?: string
}) {
  const [open, setOpen] = useState(true)
  const message = failureMessage(error)
  const recover = !(error instanceof ApiError) || error.status === 0 || error.status >= 500
  const content = (
    <>
      <p className="booking-summary-line">{courtName && courtName + ' · '}{longDateLabel(venueDateOf(interval.start))} · {timeOf(interval.start)}–{timeOf(interval.end)}</p>
      <p className="booking-notice booking-notice--warning" role="alert"><InfoIcon className="inline-icon" />{message}</p>
      <div className="booking-actions">
        {recover && <Link className="button button--ghost" to={PATHS.myBookings}>Lịch đặt của tôi</Link>}
        <Link className="button button--primary" data-autofocus to={back}>Xem lịch sân mới nhất</Link>
      </div>
    </>
  )
  return open
    ? <Dialog title="Không đặt được sân" open={open} onClose={() => setOpen(false)}>{content}</Dialog>
    : <div className="card booking-card">{content}</div>
}

function BookingForm({ quote, loadedAt, operationId, interval, back }: {
  quote: BookingQuote; loadedAt: number; operationId: string; interval: SelectedInterval; back: string
}) {
  const { getToken, signOut } = useAuth()
  const navigate = useNavigate()
  const [headcount, setHeadcount] = useState('')
  const [price, setPrice] = useState<QuotePrice>(quote)
  const [priceChanged, setPriceChanged] = useState(false)
  const [pending, setPending] = useState(false)
  const [failure, setFailure] = useState<unknown>(null)
  const [releaseError, setReleaseError] = useState(false)
  const [now, setNow] = useState(() => Date.now())
  const busy = useRef(false)
  const elapsed = Math.max(0, now - loadedAt)
  const remaining = Math.max(0, Math.ceil((Date.parse(quote.expires_at) - Date.parse(quote.server_time) - elapsed) / 1000))
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 250)
    return () => window.clearInterval(timer)
  }, [])

  const count = Number(headcount)
  const valid = /^\d+$/.test(headcount) && count >= 1 && count <= HEADCOUNT_MAX
  // BR-18 asks only for an integer of at least 1; HEADCOUNT_MAX is the smallint limit, not a rule (#232).
  const headcountError = !headcount || valid
    ? undefined
    : count > HEADCOUNT_MAX && /^\d+$/.test(headcount) ? 'Số người chơi quá lớn.' : 'Nhập số nguyên từ 1 trở lên.'
  const deadlinePassed = Date.parse(quote.cancellation_deadline) < Date.parse(quote.server_time) + elapsed
  const minutes = String(Math.floor(remaining / 60)).padStart(2, '0')
  const seconds = String(remaining % 60).padStart(2, '0')

  async function confirm(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy.current || !valid || !remaining) return
    busy.current = true
    setPending(true)
    try {
      const booking = await confirmBooking(quote.lock_id, operationId, count, price.total, await getToken())
      await navigate(PATHS.myBookings, { replace: true, state: { confirmedId: booking.id } })
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        await signOut()
        return
      }
      const changed = error instanceof ApiError ? revisedQuote(error) : undefined
      if (changed) {
        setPrice(changed)
        setPriceChanged(true)
      } else {
        setFailure(error)
      }
    } finally {
      busy.current = false
      setPending(false)
    }
  }

  async function release() {
    if (busy.current) return
    busy.current = true
    setPending(true)
    setReleaseError(false)
    try {
      await releaseBooking(quote.lock_id, operationId, await getToken())
      await navigate(back, { replace: true })
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) await signOut()
      else setReleaseError(true)
    } finally {
      busy.current = false
      setPending(false)
    }
  }

  if (failure) return <BookingFailure error={failure} interval={interval} back={back} courtName={quote.court_name} />

  const start = Date.parse(quote.start)
  const slotMs = (Date.parse(quote.end) - start) / price.slot_prices.length
  return (
    <form className="booking-grid" noValidate onSubmit={confirm}>
      <div className="card booking-card booking-form">
        <ul className="booking-summary">
          <li><CourtIcon className="inline-icon" /> {quote.court_name}</li>
          <li><CalendarIcon className="inline-icon" /> {longDateLabel(venueDateOf(quote.start))}</li>
          <li><ClockIcon className="inline-icon" /> {timeOf(quote.start)}–{timeOf(quote.end)} ({price.slot_prices.length} khung giờ)</li>
        </ul>
        <TextField
          id="headcount"
          label="Số người chơi"
          type="number"
          required
          min={1}
          max={HEADCOUNT_MAX}
          step={1}
          value={headcount}
          onChange={(event) => setHeadcount(event.target.value)}
          hint="Nhập ít nhất 1 người để xác nhận. Số người không làm thay đổi giá."
          error={headcountError}
        />
        <p className="booking-notice booking-notice--info">
          <InfoIcon className="inline-icon" />
          {deadlinePassed
            ? 'Khung giờ này đã qua hạn hủy trên web.'
            : 'Bạn có thể hủy đến ' + timeOf(quote.cancellation_deadline) + ', ' + longDateLabel(venueDateOf(quote.cancellation_deadline)) + ' (' + CANCELLATION_RULE + ').'}
        </p>
        {releaseError && <p role="alert">Chưa thể nhả khung giờ. Vui lòng thử Quay lại lần nữa.</p>}
        {!remaining && <p className="booking-notice booking-notice--warning" role="alert">{EXPIRED}</p>}
      </div>
      <aside className="card booking-card booking-price" aria-label="Giá đặt sân">
        <h2>Giá</h2>
        <ul>
          {price.slot_prices.map((amount, index) => (
            <li key={index}>
              <span>{timeOf(new Date(start + index * slotMs).toISOString())}–{timeOf(new Date(start + (index + 1) * slotMs).toISOString())}</span>
              {price.peak_slots[index] && <span className="badge badge--peak"><TagIcon className="badge__icon" /> Cao điểm</span>}
              <span className="booking-price__amount">{formatVnd(amount)}</span>
            </li>
          ))}
        </ul>
        <div className="booking-price__total"><strong>Tổng cộng</strong><strong>{formatVnd(price.total)}</strong></div>
        <p className="muted">Giá cố định theo khung giờ. Thanh toán tại sân.</p>
        {priceChanged && <p className="booking-notice booking-notice--warning" role="alert">Giá đã thay đổi. Vui lòng kiểm tra tổng mới và xác nhận lại.</p>}
        <p className="booking-timer" role="timer"><ClockIcon className="badge__icon" /> Giữ chỗ còn {minutes}:{seconds}</p>
      </aside>
      <div className="booking-actions booking-form-actions">
        <button type="submit" className="button button--primary" disabled={pending || !valid || !remaining}>
          {pending ? 'Đang xử lý…' : 'Xác nhận đặt sân'}
        </button>
        <button type="button" className="button button--ghost" onClick={() => void release()} disabled={pending}>Quay lại</button>
      </div>
    </form>
  )
}
