import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link } from 'react-router'

import {
  convertHold,
  fetchHoldQuote,
  revisedQuote,
  type Booking,
  type HoldQuote,
  type QuotePrice,
} from '../api/bookings'
import { ApiError } from '../api/client'
import type { Post } from '../api/posts'
import { useApiData } from '../api/useApiData'
import { useAuth } from '../auth/context'
import { dateTimeLabel, formatVnd, longDateLabel, timeOf, venueDateOf } from '../lib/format'
import { fieldMessage, generalMessage } from '../lib/messages'
import { closedReason } from '../lib/posts'
import { HEADCOUNT_MAX } from '../lib/validation'
import { PATHS } from '../routes'
import { Dialog } from './Dialog'
import { FormMessage, TextField } from './Field'
import { ClockIcon, InfoIcon } from './Icons'
import { LoadError } from './LoadError'
import { LoadingState } from './LoadingState'

/**
 * M-04 "Sân" card (PA3 Figure 6.2i): the court of the post; its status badge is in the page
 * header. While the hold is valid it shows the time left by server time, the quote and
 * "Xác nhận đặt sân" (F09, UC-15, FR-47); afterwards it says whether the court is booked, or
 * why the post has no court (FR-32, BR-08).
 */
export function MatchCourtCard({ post, onConverted, onStale }: {
  post: Post
  /** The hold became the post's booking: the page shows it and loads the post again. */
  onConverted: (booking: Booking) => void
  /** The post changed meanwhile (for example the hold expired): load it again. */
  onStale: () => void
}) {
  if (post.court_status === 'held') {
    return <HeldCourt key={[post.id, post.approved_headcount, post.updated_at].join(':')} post={post} onConverted={onConverted} onStale={onStale} />
  }
  return (
    <section className="card match-court" aria-labelledby="match-court-title">
      <h2 id="match-court-title" className="card__title">Sân</h2>
      {post.court_status === 'court_secured' ? (
        <p>
          Lịch đặt sân của kèo nằm trong <Link to={PATHS.myBookings}>Lịch đặt của tôi</Link>.
        </p>
      ) : (
        <p className="muted">{closedReason(post)}</p>
      )}
    </section>
  )
}

function HeldCourt({ post, onConverted, onStale }: {
  post: Post
  onConverted: (booking: Booking) => void
  onStale: () => void
}) {
  const { getToken, signOut } = useAuth()
  const quote = useApiData(`hold-quote:${post.id}`, async (signal) => {
    const token = await getToken()
    if (!token) throw new ApiError(401, 'unauthorized', 'The session has ended.')
    return fetchHoldQuote(post.id, token, signal)
  })
  const [confirming, setConfirming] = useState(false)
  const sessionEnded = quote.error instanceof ApiError && quote.error.status === 401
  // The hold ended or was converted in another tab: the post shows its current status.
  const stale = quote.error instanceof ApiError && ['hold_expired', 'hold_converted'].includes(quote.error.code)
  useEffect(() => {
    if (sessionEnded) void signOut()
    else if (stale) onStale()
  }, [sessionEnded, stale, signOut, onStale])

  return (
    <section className="card match-court" aria-labelledby="match-court-title">
      <h2 id="match-court-title" className="card__title">Sân</h2>
      {quote.loading || sessionEnded || stale ? (
        <LoadingState label="Đang tải giá sân…" />
      ) : quote.data && quote.loadedAt !== null ? (
        <>
          <HoldCountdown quote={quote.data} loadedAt={quote.loadedAt} />
          <p className="match-court__price">
            <span>
              {quote.data.slot_prices.length} khung giờ · {timeOf(quote.data.start)}–{timeOf(quote.data.end)}
            </span>
            <strong>{formatVnd(quote.data.total)}</strong>
          </p>
          <button type="button" className="button button--primary button--block" onClick={() => setConfirming(true)}>
            Xác nhận đặt sân
          </button>
          <p className="field__hint">
            Hệ thống kiểm tra lại hạn giữ và lịch sân trước khi xác nhận. Duyệt đủ người không có nghĩa là sân đã được đặt.
          </p>
          {confirming && (
            <ConfirmCourtDialog
              quote={quote.data}
              onClose={() => setConfirming(false)}
              onConverted={onConverted}
              onStale={onStale}
            />
          )}
        </>
      ) : (
        <LoadError error={quote.error} what="giá sân" onRetry={quote.reload} />
      )}
    </section>
  )
}

/** "Còn 1 giờ 12 phút", counted from the server time of the quote (NFR-07). */
function HoldCountdown({ quote, loadedAt }: { quote: HoldQuote; loadedAt: number }) {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 15_000)
    return () => window.clearInterval(timer)
  }, [])
  const left = Date.parse(quote.hold_expires_at) - Date.parse(quote.server_time) - Math.max(0, now - loadedAt)
  return (
    <p className="match-court__countdown">
      <ClockIcon className="inline-icon" />
      <span>
        <strong>{left > 0 ? timeLeft(left) : 'Đã hết hạn giữ'}</strong>
        <br />
        <span className="muted">Hết hạn giữ lúc {dateTimeLabel(quote.hold_expires_at)}</span>
      </span>
    </p>
  )
}

function timeLeft(ms: number): string {
  const minutes = Math.floor(ms / 60_000)
  if (minutes < 1) return 'Còn dưới 1 phút'
  const hours = Math.floor(minutes / 60)
  return hours ? `Còn ${hours} giờ ${minutes % 60} phút` : `Còn ${minutes} phút`
}

/** PA3 Figure 6.2k: p prefilled as h + q (FR-47, BR-18); the host accepts the current quote. */
function ConfirmCourtDialog({ quote, onClose, onConverted, onStale }: {
  quote: HoldQuote
  onClose: () => void
  onConverted: (booking: Booking) => void
  onStale: () => void
}) {
  const { getToken, signOut } = useAuth()
  const [headcount, setHeadcount] = useState(String(quote.min_headcount))
  const [price, setPrice] = useState<QuotePrice>(quote)
  const [priceChanged, setPriceChanged] = useState(false)
  const [fieldError, setFieldError] = useState<string>()
  const [message, setMessage] = useState<string>()
  const [closed, setClosed] = useState(false)
  const [pending, setPending] = useState(false)
  const busy = useRef(false)
  const count = Number(headcount)

  function headcountError(): string | undefined {
    if (!/^\d+$/.test(headcount.trim())) return 'Vui lòng nhập số người chơi.'
    if (count < quote.min_headcount) return fieldMessage('headcount', 'below_planned')
    if (count > HEADCOUNT_MAX) return fieldMessage('headcount', 'out_of_range')
    return undefined
  }

  async function confirm(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy.current || closed) return
    const invalid = headcountError()
    setFieldError(invalid)
    if (invalid) return
    busy.current = true
    setPending(true)
    setMessage(undefined)
    try {
      const token = await getToken()
      if (!token) throw new ApiError(401, 'unauthorized', 'The session has ended.')
      const booking = await convertHold(quote, count, price.total, token)
      setClosed(true) // the post reloads as Court Secured and this modal goes away; no second submit
      onConverted(booking)
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        void signOut()
        return
      }
      const revised = error instanceof ApiError ? revisedQuote(error) : undefined
      if (revised) {
        // UC-15 A3, AC-48: show the new total; confirming again accepts it.
        setPrice(revised)
        setPriceChanged(true)
      } else if (error instanceof ApiError && error.fields.length > 0) {
        const issue = error.fields[0]
        if (issue.field === 'headcount') setFieldError(fieldMessage(issue.field, issue.code))
        else setMessage(fieldMessage(issue.field, issue.code))
      } else {
        setMessage(generalMessage(error))
        if (error instanceof ApiError && error.code === 'hold_expired') {
          setClosed(true) // UC-15 E1, AC-47: nothing was booked; the post now shows Hold Expired
          onStale()
        }
      }
    } finally {
      busy.current = false
      setPending(false)
    }
  }

  const date = longDateLabel(venueDateOf(quote.start))
  return (
    <Dialog open title="Xác nhận đặt sân?" onClose={onClose} locked={pending}>
      <form className="form" noValidate onSubmit={(event) => void confirm(event)}>
        {message && <FormMessage kind="error">{message}</FormMessage>}
        <dl className="booking-details">
          <div><dt>Sân</dt><dd>{quote.court_name}</dd></div>
          <div><dt>Thời gian</dt><dd>{date} · {timeOf(quote.start)}–{timeOf(quote.end)}</dd></div>
        </dl>
        <TextField
          id="confirm-court-headcount"
          label="Số người chơi"
          required
          type="number"
          inputMode="numeric"
          min={quote.min_headcount}
          max={HEADCOUNT_MAX}
          step={1}
          data-autofocus
          value={headcount}
          disabled={pending || closed}
          error={fieldError}
          hint={`Ít nhất ${quote.min_headcount} người (nhóm của bạn và những người đã được duyệt) · không làm thay đổi giá`}
          onChange={(event) => {
            setHeadcount(event.target.value)
            setFieldError(undefined)
          }}
        />
        <p className="match-court__price">
          <span>Tổng tiền sân</span>
          <strong>{formatVnd(price.total)} · thanh toán tại sân</strong>
        </p>
        {priceChanged && (
          <p className="booking-notice booking-notice--warning" role="alert">
            <InfoIcon className="inline-icon" />
            Giá sân vừa thay đổi thành {formatVnd(price.total)}. Bấm “Xác nhận đặt sân” để đồng ý với giá mới.
          </p>
        )}
        <p className="booking-notice booking-notice--info">
          <InfoIcon className="inline-icon" />
          Hệ thống sẽ kiểm tra lại hạn giữ sân và lịch sân. Nếu đã hết hạn giữ, sân không xác nhận được và bạn cần chọn khung giờ khác.
        </p>
        <div className="button-row dialog__actions">
          <button type="button" className="button button--ghost" onClick={onClose} disabled={pending}>
            Quay lại
          </button>
          <button type="submit" className="button button--primary" disabled={pending || closed}>
            {pending ? 'Đang xác nhận…' : 'Xác nhận đặt sân'}
          </button>
        </div>
      </form>
    </Dialog>
  )
}
