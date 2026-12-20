import { useCallback } from 'react'
import { Link, useSearchParams } from 'react-router'

import { fetchSchedule, fetchVenue, type CourtSchedule, type Venue } from '../api/courts'
import { useApiData } from '../api/useApiData'
import { DateField } from '../components/DateField'
import { SelectField } from '../components/Field'
import { BanIcon, CheckCircleIcon, ClockIcon, CourtIcon, InfoIcon, MapPinIcon, TagIcon } from '../components/Icons'
import { LoadError } from '../components/LoadError'
import { LoadingState } from '../components/LoadingState'
import { courtPhoto } from '../lib/courtPhotos'
import { formatVnd, isIsoDate, venueToday } from '../lib/format'
import { usePageTitle } from '../lib/usePageTitle'
import { DAY_PARTS, dayPartLabel, inDayPart, isDayPart, priceRange, priceRows, slotUnit, venueAddress, type DayPart } from '../lib/venue'
import { courtUrl } from '../routes'

/**
 * G-01 Court list (UC-04 step 1; FR-07): the courts with their description, the venue's address,
 * operating hours and price list, and how many slots are still free on the chosen day. Public:
 * guests see the same page as players. The filters live in the URL (?date=&part=&free=1), so a
 * link or a reload keeps them.
 */
export function CourtListPage() {
  usePageTitle('Đặt sân cầu lông')
  const [params, setParams] = useSearchParams()
  const rawDate = params.get('date')
  const chosenDate = isIsoDate(rawDate) ? rawDate : null
  const rawPart = params.get('part')
  const part: DayPart = isDayPart(rawPart) ? rawPart : 'all'
  const freeOnly = params.get('free') === '1'
  const today = venueToday()

  const venue = useApiData('venue', fetchVenue)
  const loadSchedule = useCallback((signal: AbortSignal) => fetchSchedule({ date: chosenDate }, signal), [chosenDate])
  const schedule = useApiData(`schedule:${chosenDate ?? 'today'}`, loadSchedule)

  // Without ?date=, the server decides which day is today (NFR-07).
  const shownDate = schedule.data?.date ?? chosenDate ?? today

  function update(changes: Record<string, string | null>) {
    const next = new URLSearchParams(params)
    for (const [key, value] of Object.entries(changes)) {
      if (value === null) next.delete(key)
      else next.set(key, value)
    }
    setParams(next, { replace: true })
  }

  function retry() {
    venue.reload()
    schedule.reload()
  }

  const courtCount = schedule.data?.courts.length ?? 0

  return (
    <section className="page">
      <h1 className="page__title page__title--tight">Đặt sân cầu lông</h1>
      <p className="page__lead muted">
        {courtCount > 0 ? `${courtCount} sân tại một cơ sở · ` : ''}cùng một bảng giá cho mọi sân · xem giờ trống
        không cần tài khoản
      </p>

      {venue.error ? (
        <LoadError error={venue.error} what="thông tin cơ sở" onRetry={retry} />
      ) : venue.data ? (
        <VenueSummary venue={venue.data} />
      ) : null}

      <div className="filters filters--courts" role="search" aria-label="Lọc sân">
        <DateField
          id="court-list-date"
          value={shownDate}
          today={today}
          onChange={(date) => update({ date })}
        />
        <SelectField
          id="court-list-part"
          label="Buổi"
          value={part}
          onChange={(event) => update({ part: event.target.value === 'all' ? null : event.target.value })}
        >
          {DAY_PARTS.map((option) => (
            <option key={option.value} value={option.value}>
              {dayPartLabel(option.value, venue.data)}
            </option>
          ))}
        </SelectField>
        <label className="switch">
          <input
            type="checkbox"
            className="switch__input"
            checked={freeOnly}
            onChange={(event) => update({ free: event.target.checked ? '1' : null })}
          />
          <span className="switch__track" aria-hidden="true" />
          Chỉ hiện sân còn trống
        </label>
      </div>

      {schedule.loading ? (
        <LoadingState label="Đang tải danh sách sân…" />
      ) : schedule.error ? (
        <LoadError error={schedule.error} what="danh sách sân" onRetry={retry} />
      ) : schedule.data ? (
        <CourtCards
          courts={schedule.data.courts}
          venue={venue.data}
          date={shownDate}
          part={part}
          freeOnly={freeOnly}
          onShowAll={() => update({ free: null, part: null })}
        />
      ) : null}
    </section>
  )
}

function VenueSummary({ venue }: { venue: Venue }) {
  const rows = priceRows(venue)
  return (
    <ul className="venue-bar card" aria-label="Thông tin cơ sở">
      <li>
        <MapPinIcon className="inline-icon" />
        <span>{venueAddress(venue)}</span>
      </li>
      <li>
        <ClockIcon className="inline-icon" />
        <span>
          Mở cửa hằng ngày {venue.opening_time}–{venue.closing_time}
        </span>
      </li>
      <li>
        <InfoIcon className="inline-icon" />
        <span>Thanh toán tại sân – không thanh toán online</span>
      </li>
      <li className="venue-bar__pricing">
        <TagIcon className="inline-icon" />
        <dl className="venue-bar__prices" aria-label="Giá sân">
          {rows.map((row) => (
            <div key={`${row.kind}-${row.price}`} className="venue-bar__price">
              <dt>
                {row.kind === 'base' ? 'Giờ thường' : 'Cao điểm'}
                <span className="venue-bar__periods">
                  {row.periods.map((period, index) => (
                    <span key={period}>{period}{index < row.periods.length - 1 ? ', ' : ''}</span>
                  ))}
                </span>
              </dt>
              <dd>{formatVnd(row.price)}/{slotUnit(venue)}</dd>
            </div>
          ))}
        </dl>
      </li>
    </ul>
  )
}

function availabilityOf(court: CourtSchedule, part: DayPart): number {
  return court.slots.filter((slot) => slot.status === 'available' && inDayPart(slot, part)).length
}

function CourtCards({
  courts,
  venue,
  date,
  part,
  freeOnly,
  onShowAll,
}: {
  courts: CourtSchedule[]
  venue: Venue | null
  date: string
  part: DayPart
  freeOnly: boolean
  onShowAll: () => void
}) {
  const withCounts = courts.map((court) => ({ court, free: availabilityOf(court, part) }))
  const shown = freeOnly ? withCounts.filter((item) => item.free > 0) : withCounts
  const range = venue ? priceRange(venue) : null
  const unit = venue ? slotUnit(venue) : 'giờ'

  if (courts.length === 0) {
    return <p className="empty-state card">Cơ sở chưa có sân nào.</p>
  }

  return (
    <>
      <p className="result-count muted" aria-live="polite">
        {shown.length} sân
      </p>
      {shown.length === 0 ? (
        <div className="empty-state card">
          <p>Không có sân nào còn khung giờ trống trong buổi này. Hãy chọn ngày hoặc buổi khác.</p>
          <button type="button" className="button button--ghost" onClick={onShowAll}>
            Xem tất cả sân
          </button>
        </div>
      ) : (
        <ul className="court-grid">
          {shown.map(({ court: { court }, free }) => {
            const suspended = court.status === 'suspended'
            const photo = courtPhoto(court.name)
            return (
              <li key={court.id} className="court-card card">
                {photo ? (
                  <div className={'court-card__visual court-card__visual--photo' + (suspended ? ' court-card__visual--off' : '')} aria-hidden="true">
                    <img src={photo.card} alt="" width={800} height={400} loading="lazy" decoding="async" />
                  </div>
                ) : (
                  <div className="court-card__visual" aria-hidden="true">
                    <CourtIcon />
                  </div>
                )}
                <div className="court-card__body">
                  <h2 className="court-card__name">{court.name}</h2>
                  {court.description && <p className="court-card__desc muted">{court.description}</p>}
                  <div className="court-card__meta">
                    {range && (
                      <p className="court-card__price">
                        {range.min === range.max
                          ? formatVnd(range.min)
                          : `${formatVnd(range.min).replace(' đ', '')}–${formatVnd(range.max)}`}
                        /{unit}
                      </p>
                    )}
                    {suspended ? (
                      <span className="availability availability--none">
                        <BanIcon className="availability__icon" /> Tạm ngưng nhận đặt
                      </span>
                    ) : free > 0 ? (
                      <span className="availability availability--free">
                        <CheckCircleIcon className="availability__icon" /> Còn {free} khung giờ trống
                      </span>
                    ) : (
                      <span className="availability availability--none">
                        <BanIcon className="availability__icon" /> Hết giờ trống
                      </span>
                    )}
                  </div>
                  <Link className="button button--ghost button--block" to={courtUrl(court.id, date)}>
                    Xem chi tiết<span className="visually-hidden"> {court.name}</span>
                  </Link>
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </>
  )
}
