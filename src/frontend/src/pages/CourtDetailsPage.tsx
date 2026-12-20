import { useCallback, useState } from 'react'
import { Link, useLocation, useParams, useSearchParams } from 'react-router'

import { ApiError } from '../api/client'
import { fetchCourt, fetchSchedule, fetchVenue, type CourtSchedule, type Slot } from '../api/courts'
import { useApiData } from '../api/useApiData'
import { useAuth, type AuthStatus } from '../auth/context'
import { DateField } from '../components/DateField'
import { Dialog } from '../components/Dialog'
import { ChevronRightIcon, InfoIcon, RefreshIcon } from '../components/Icons'
import { LoadError } from '../components/LoadError'
import { LoadingState } from '../components/LoadingState'
import { SlotGrid, SlotLegend } from '../components/SlotGrid'
import { HoursCard, PriceCard } from '../components/VenueCards'
import { courtPhoto } from '../lib/courtPhotos'
import { addDays, formatVnd, isIsoDate, longDateLabel, shortDateLabel, timeOf, venueToday } from '../lib/format'
import { SOFT_LOCK_MINUTES } from '../lib/policy'
import {
  findRange,
  isRangeAvailable,
  rangeTotal,
  toggleSlot,
  type SlotRange,
} from '../lib/slots'
import { useAutoRefresh } from '../lib/useAutoRefresh'
import { usePageTitle } from '../lib/usePageTitle'
import {
  bookingUrl,
  loginUrl,
  newMatchUrl,
  parseCourtId,
  PATHS,
  registerUrl,
  type SelectedInterval,
} from '../routes'

/** G-02 Court details (UC-04; FR-07–FR-09). Parses the court id, then shows the court. */
export function CourtDetailsPage() {
  const { courtId } = useParams()
  const id = parseCourtId(courtId)
  if (id === null) return <CourtNotFound />
  return <CourtDetails key={id} courtId={id} />
}

function CourtNotFound() {
  usePageTitle('Không tìm thấy sân')
  return (
    <section className="page page--narrow">
      <h1 className="page__title">Không tìm thấy sân</h1>
      <p>Sân này không tồn tại hoặc đã bị xoá khỏi danh sách.</p>
      <Link className="button button--primary" to={PATHS.home}>
        Xem danh sách sân
      </Link>
    </section>
  )
}

type PendingAction = 'book' | 'match'

/**
 * The daily schedule of one court. Each slot shows its time, price and one FR-09 label. Guests
 * and players choose consecutive Available slots (the choice lives in the URL as
 * ?date=&from=&to=, so it survives a reload and the trip through log-in, G-03); a player then
 * continues to P-03 (book now, F03) or M-03 (create a match, F06). A Held slot explains why it
 * cannot be booked without naming its owner (UC-04 A2, BR-16).
 */
function CourtDetails({ courtId }: { courtId: number }) {
  const { status, profile } = useAuth()
  const location = useLocation()
  const [params, setParams] = useSearchParams()
  const rawDate = params.get('date')
  const chosenDate = isIsoDate(rawDate) ? rawDate : null
  const from = params.get('from')
  const to = params.get('to')
  const today = venueToday()

  const venue = useApiData('venue', fetchVenue)
  const loadCourt = useCallback((signal: AbortSignal) => fetchCourt(courtId, signal), [courtId])
  const courtInfo = useApiData(`court:${courtId}`, loadCourt)
  const loadSchedule = useCallback(
    (signal: AbortSignal) => fetchSchedule({ date: chosenDate, courtId }, signal),
    [chosenDate, courtId],
  )
  const schedule = useApiData(`schedule:${courtId}:${chosenDate ?? 'today'}`, loadSchedule)
  const { reload } = schedule

  const [heldSlot, setHeldSlot] = useState<Slot | null>(null)
  const [pending, setPending] = useState<PendingAction | null>(null)

  // FR-08: the labels follow server time. Refresh every minute while the tab is visible and
  // whenever the user comes back to it; nothing else extends or changes a claim (FR-17).
  useAutoRefresh(reload)

  const day: CourtSchedule | null = schedule.data?.courts[0] ?? null
  // The schedule carries the freshest court status; the court request fills the header earlier.
  const court = day?.court ?? courtInfo.data
  usePageTitle(court ? court.name : 'Chi tiết sân')

  // Only GET /courts/{id} decides that the court does not exist; a 404 of /schedule can also mean
  // that the venue is not configured, which the schedule card reports as a load error.
  if (courtInfo.error instanceof ApiError && courtInfo.error.status === 404) return <CourtNotFound />

  const shownDate = schedule.data?.date ?? chosenDate ?? today
  const slots = day?.slots ?? []
  const urlRange = findRange(slots, from, to)
  const selection: SlotRange | null = urlRange && isRangeAvailable(slots, urlRange) ? urlRange : null
  // A choice that is no longer free (taken meanwhile, or an old link): say so, never keep it.
  const selectionLost = Boolean((from || to) && day && !selection)

  const isAdmin = profile?.role === 'admin'
  const selectable = !isAdmin

  function update(changes: Record<string, string | null>) {
    const next = new URLSearchParams(window.location.search)
    for (const [key, value] of Object.entries(changes)) {
      if (value === null) next.delete(key)
      else next.set(key, value)
    }
    setParams(next, { replace: true })
  }

  function choose(range: SlotRange | null) {
    // Only from/to change: the date stays as it is, so the schedule is not loaded again.
    if (!range) return update({ from: null, to: null })
    update({ from: timeOf(slots[range.first].start), to: timeOf(slots[range.last].end) })
  }

  function chooseSlot(index: number) {
    // The URL changes before a router transition re-renders this screen. A rapid second
    // selection must extend the choice already in the URL instead of the previous render.
    const current = new URLSearchParams(window.location.search)
    if (current.get('date') !== rawDate) return
    const range = findRange(slots, current.get('from'), current.get('to'))
    choose(toggleSlot(slots, range && isRangeAvailable(slots, range) ? range : null, index))
  }

  const interval: SelectedInterval | null = selection
    ? { courtId, start: slots[selection.first].start, end: slots[selection.last].end }
    : null
  // After log-in (G-03), come back to the same day even if it is past midnight by then.
  const returnParams = new URLSearchParams(params)
  returnParams.set('date', shownDate)
  const here = `${location.pathname}?${returnParams.toString()}`
  const photo = court ? courtPhoto(court.name) : null

  return (
    <section className="page">
      <nav className="breadcrumb" aria-label="Đường dẫn">
        <ol>
          <li>
            <Link to={chosenDate ? `${PATHS.home}?date=${chosenDate}` : PATHS.home}>Sân</Link>
          </li>
          <li aria-current="page">
            <ChevronRightIcon className="breadcrumb__sep" />
            {court?.name ?? '…'}
          </li>
        </ol>
      </nav>

      {!court ? (
        courtInfo.error && schedule.error ? (
          <>
            <h1 className="page__title">Chi tiết sân</h1>
            <LoadError
              error={schedule.error}
              what="thông tin sân"
              onRetry={() => {
                courtInfo.reload()
                reload()
              }}
            />
          </>
        ) : (
          <LoadingState label="Đang tải thông tin sân…" />
        )
      ) : (
        <>
          {photo && (
            <div className={'court-hero' + (court.status === 'suspended' ? ' court-hero--off' : '')} aria-hidden="true">
              <img src={photo.hero} alt="" width={1500} height={500} decoding="async" />
            </div>
          )}
          <header className="court-head">
            <h1 className="page__title page__title--tight">
              {court.name}
              {court.status === 'suspended' && <span className="badge badge--off">Tạm ngưng</span>}
            </h1>
            <p className="page__lead muted">
              {court.description ? `${court.description} · ` : ''}cùng bảng giá với mọi sân
            </p>
          </header>

          {venue.error ? (
            <LoadError error={venue.error} what="bảng giá và giờ mở cửa" onRetry={venue.reload} />
          ) : venue.data ? (
            <div className="venue-cards">
              <PriceCard venue={venue.data} />
              <HoursCard venue={venue.data} />
            </div>
          ) : null}

          <section className="card schedule-card" aria-labelledby="schedule-title">
            <div className="schedule-card__head">
              <div>
                <h2 id="schedule-title" className="card__title">
                  Khung giờ trống
                </h2>
                <p className="muted">
                  {selectable
                    ? 'Chọn một hoặc nhiều khung giờ liền nhau'
                    : 'Quản trị viên xem lịch tại đây; lịch đặt qua điện thoại hoặc tại quầy được nhập ở trang Lịch sân.'}
                </p>
              </div>
              <DateField
                id="court-date"
                value={shownDate}
                today={today}
                onChange={(date) => update({ date, from: null, to: null })}
              />
            </div>

            <SlotLegend selectable={selectable} />

            {schedule.loading ? (
              <LoadingState label="Đang tải lịch sân…" />
            ) : schedule.error || !day ? (
              <LoadError error={schedule.error} what="lịch sân" onRetry={reload} />
            ) : (
              <>
                {court.status === 'suspended' ? (
                  <p className="notice">
                    <InfoIcon className="inline-icon" /> Sân đang tạm ngưng nhận lịch đặt mới. Các lịch đã đặt và kèo
                    đang giữ sân vẫn được giữ nguyên.
                  </p>
                ) : day.available_slots === 0 ? (
                  <div className="notice">
                    <InfoIcon className="inline-icon" />
                    <span>
                      {longDateLabel(shownDate)} không còn khung giờ trống. Hãy chọn ngày khác hoặc sân khác.{' '}
                      <button
                        type="button"
                        className="link-button"
                        onClick={() => update({ date: addDays(shownDate, 1), from: null, to: null })}
                      >
                        Xem ngày sau
                      </button>{' '}
                      ·{' '}
                      <Link to={`${PATHS.home}?date=${shownDate}`}>Xem sân khác</Link>
                    </span>
                  </div>
                ) : null}

                {selectionLost && (
                  <p className="notice notice--warning" role="alert">
                    <InfoIcon className="inline-icon" />
                    <span>
                      Khung giờ bạn chọn không còn trống hoặc không hợp lệ. Vui lòng chọn lại.{' '}
                      <button type="button" className="link-button" onClick={() => choose(null)}>
                        Bỏ chọn
                      </button>
                    </span>
                  </p>
                )}

                <SlotGrid
                  label={`Khung giờ của ${court.name}, ${longDateLabel(shownDate)}`}
                  slots={slots}
                  selection={selection}
                  selectable={selectable}
                  onToggle={chooseSlot}
                  onHeld={setHeldSlot}
                />
              </>
            )}

            <div className="schedule-card__foot">
              <p className="muted">
                Bàn phím: Tab vào lưới, phím mũi tên để di chuyển, Space để chọn/bỏ chọn. “Giữ cho kèo” là khung giờ
                đang được giữ tạm cho một kèo tuyển người.
              </p>
              <p className="schedule-card__updated muted">
                {schedule.refreshing
                  ? 'Đang cập nhật…'
                  : schedule.loadedAt
                    ? `Cập nhật lúc ${timeOf(new Date(schedule.loadedAt).toISOString())}`
                    : null}
                <button type="button" className="link-button" onClick={reload} disabled={schedule.refreshing}>
                  <RefreshIcon className="inline-icon" /> Làm mới
                </button>
              </p>
            </div>
          </section>

          {selection && interval && (
            <SelectionBar
              courtName={court.name}
              date={shownDate}
              slots={slots}
              selection={selection}
              interval={interval}
              status={status}
              isAdmin={isAdmin}
              onSignInRequired={setPending}
            />
          )}

          <HeldSlotDialog slot={heldSlot} onClose={() => setHeldSlot(null)} onRefresh={reload} />
          <SignInDialog
            action={pending}
            courtName={court.name}
            slots={slots}
            selection={selection}
            returnTo={here}
            onClose={() => setPending(null)}
          />
        </>
      )}
    </section>
  )
}

function priceBreakdown(slots: readonly Slot[], selection: SlotRange): string {
  const counts = new Map<number, number>()
  for (let i = selection.first; i <= selection.last; i += 1) {
    counts.set(slots[i].price, (counts.get(slots[i].price) ?? 0) + 1)
  }
  return [...counts].map(([price, count]) => `${count} × ${formatVnd(price)}`).join(' + ')
}

function SelectionBar({
  courtName,
  date,
  slots,
  selection,
  interval,
  status,
  isAdmin,
  onSignInRequired,
}: {
  courtName: string
  date: string
  slots: readonly Slot[]
  selection: SlotRange
  interval: SelectedInterval
  status: AuthStatus
  isAdmin: boolean
  onSignInRequired: (action: PendingAction) => void
}) {
  const count = selection.last - selection.first + 1
  const signedIn = status === 'signed_in'
  return (
    <div className="selection-bar" aria-live="polite">
      <div className="selection-bar__text">
        <p className="selection-bar__title">
          Đã chọn {count} khung giờ · {courtName} · {shortDateLabel(date)} · {timeOf(interval.start)}–
          {timeOf(interval.end)}
        </p>
        <p className="muted">
          Tổng {formatVnd(rangeTotal(slots, selection))} ({priceBreakdown(slots, selection)}) · thanh toán tại sân.
          Giá cuối cùng được tính lại khi xác nhận.
        </p>
      </div>
      {!isAdmin && (
        <div className="selection-bar__actions">
          {signedIn ? (
            <>
              <Link className="button button--ghost" to={newMatchUrl(interval)}>
                Tạo kèo
              </Link>
              <Link className="button button--primary" to={bookingUrl(interval)}>
                Đặt sân ngay
              </Link>
            </>
          ) : (
            <>
              <button
                type="button"
                className="button button--ghost"
                disabled={status === 'loading'}
                onClick={() => onSignInRequired('match')}
              >
                Tạo kèo
              </button>
              <button
                type="button"
                className="button button--primary"
                disabled={status === 'loading'}
                onClick={() => onSignInRequired('book')}
              >
                Đặt sân ngay
              </button>
            </>
          )}
        </div>
      )}
    </div>
  )
}

/** UC-04 A2: why a Held slot cannot be booked, without disclosing who holds it (BR-16). */
function HeldSlotDialog({ slot, onClose, onRefresh }: { slot: Slot | null; onClose: () => void; onRefresh: () => void }) {
  const title = slot ? `Khung giờ ${timeOf(slot.start)}–${timeOf(slot.end)} đang được giữ` : ''
  return (
    <Dialog open={slot !== null} onClose={onClose} title={title}>
      {slot?.held_kind === 'soft_lock' ? (
        <p>
          Một người chơi khác đang ở bước xác nhận đặt sân cho khung giờ này. Nếu họ không hoàn tất trong thời gian
          giữ chỗ (tối đa {SOFT_LOCK_MINUTES} phút), khung giờ sẽ trống lại.
        </p>
      ) : (
        <p>
          Khung giờ này đang được giữ tạm cho một kèo tuyển người, nên chưa thể đặt trực tiếp. Nếu chủ kèo không xác
          nhận đặt sân trước hạn giữ chỗ, khung giờ sẽ trống lại. Bạn cũng có thể tìm kèo này trên bảng kèo để xin
          tham gia.
        </p>
      )}
      <p className="muted">Để bảo vệ quyền riêng tư, hệ thống không hiển thị ai đang giữ khung giờ.</p>
      <div className="button-row dialog__actions">
        {slot?.held_kind === 'recruitment_hold' && (
          <Link className="button button--ghost" to={PATHS.matches}>
            Xem kèo đang tuyển
          </Link>
        )}
        <button
          type="button"
          className="button button--primary"
          data-autofocus
          onClick={() => {
            onClose()
            onRefresh()
          }}
        >
          Làm mới lịch
        </button>
      </div>
    </Dialog>
  )
}

/** G-03 Sign-in required: a guest tried to book or create a match (UC-02 A1, UC-01). */
function SignInDialog({
  action,
  courtName,
  slots,
  selection,
  returnTo,
  onClose,
}: {
  action: PendingAction | null
  courtName: string
  slots: readonly Slot[]
  selection: SlotRange | null
  returnTo: string
  onClose: () => void
}) {
  const range = selection ? `${timeOf(slots[selection.first].start)}–${timeOf(slots[selection.last].end)}` : ''
  const title =
    action === 'match' ? `Đăng nhập để tạo kèo ở ${courtName}, ${range}` : `Đăng nhập để đặt ${courtName}, ${range}`
  return (
    <Dialog open={action !== null && selection !== null} onClose={onClose} title={title}>
      <p>
        Khách có thể xem sân, giá và giờ trống. Để đặt sân hoặc tạo kèo, bạn cần có tài khoản. Sau khi đăng nhập, bạn
        quay lại đúng các khung giờ đã chọn.
      </p>
      <div className="dialog__actions dialog__actions--split">
        <Link className="button button--primary" to={loginUrl(returnTo)} data-autofocus>
          Đăng nhập
        </Link>
        <Link className="button button--ghost" to={registerUrl(returnTo)}>
          Tạo tài khoản
        </Link>
      </div>
    </Dialog>
  )
}
