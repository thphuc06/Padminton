import { useCallback, useState } from 'react'
import { Link, useSearchParams } from 'react-router'

import { fetchVenue } from '../api/courts'
import { fetchBoard } from '../api/posts'
import { useApiData } from '../api/useApiData'
import { useAuth } from '../auth/context'
import { BoardCard } from '../components/BoardCard'
import { DateInput } from '../components/DateInput'
import { SelectField } from '../components/Field'
import { LoadError } from '../components/LoadError'
import { LoadingState } from '../components/LoadingState'
import { filterParams, hasFilters, readFilters, SORT_OPTIONS, startTimes, type BoardFilters } from '../lib/board'
import { dateLabel, isIsoDate, venueToday } from '../lib/format'
import { SELF_REPORTED_NOTE, SKILL_LEVELS, skillOptionLabel } from '../lib/skills'
import { useAutoRefresh } from '../lib/useAutoRefresh'
import { usePageTitle } from '../lib/usePageTitle'
import { PATHS } from '../routes'

/** Posts shown at first and added by "Xem thêm": the API returns the whole board (one venue). */
const PAGE_SIZE = 12

/**
 * M-01 Match board (UC-09; FR-36–FR-38). Public. Lists only the posts accepting requests, as
 * the server returns them (BR-19); filters are combined with AND and live in the URL.
 */
export function MatchBoardPage() {
  usePageTitle('Kèo đang tuyển')
  const { profile } = useAuth()
  const [params, setParams] = useSearchParams()
  const filters = readFilters(params)
  const query = filterParams(filters).toString()

  const load = useCallback((signal: AbortSignal) => fetchBoard(query, signal), [query])
  const board = useApiData(`board:${query}`, load)
  // Posts leave the board at their hold deadline or start time, by server time (BR-19).
  useAutoRefresh(board.reload)
  // How many posts are shown; back to the first page whenever the filters change.
  const [more, setMore] = useState({ query, count: PAGE_SIZE })
  const limit = more.query === query ? more.count : PAGE_SIZE

  function update(changes: Partial<BoardFilters>) {
    setParams(filterParams({ ...filters, ...changes }), { replace: true })
  }

  function clearFilters() {
    update({ skill: null, date: null, startFrom: null, startTo: null })
  }

  return (
    <section className="page">
      <div className="board-head">
        <div>
          <h1 className="page__title page__title--tight">Kèo đang tuyển</h1>
          <p className="page__lead muted">
            Tham gia kèo đang mở cùng nhóm của bạn · muốn làm chủ kèo, hãy chọn khung giờ của một sân rồi bấm “Tạo
            kèo”
          </p>
        </div>
        {profile?.role !== 'admin' && (
          <Link className="button button--primary" to={PATHS.home}>
            Tìm sân để tạo kèo
          </Link>
        )}
      </div>

      <Filters filters={filters} onChange={update} />

      {board.loading ? (
        <LoadingState label="Đang tải danh sách kèo…" />
      ) : board.error || !board.data ? (
        // UC-09 E2: an error, never an empty board.
        <LoadError error={board.error} what="danh sách kèo" onRetry={board.reload} />
      ) : (
        <>
          <p className="result-count muted" aria-live="polite">
            {board.data.length} kèo
          </p>
          {board.data.length === 0 ? (
            // UC-09 A1, AC-36
            <div className="empty-state card">
              <h2 className="card__title">Không có kèo phù hợp</h2>
              {hasFilters(filters) ? (
                <>
                  <p className="muted">
                    Không có kèo đang tuyển nào khớp với bộ lọc đã chọn. Hãy xóa bộ lọc hoặc chọn ngày khác.
                  </p>
                  <button type="button" className="button button--ghost" onClick={clearFilters}>
                    Xóa bộ lọc
                  </button>
                </>
              ) : (
                <p className="muted">Hiện chưa có kèo nào đang tuyển người.</p>
              )}
            </div>
          ) : (
            <>
              <ul className="match-list">
                {board.data.slice(0, limit).map((post) => (
                  <BoardCard key={post.id} post={post} board={query} />
                ))}
              </ul>
              {board.data.length > limit && (
                <div className="board-more">
                  <p className="muted">
                    Đang hiện {limit}/{board.data.length} kèo
                  </p>
                  <button
                    type="button"
                    className="button button--ghost"
                    onClick={() => setMore({ query, count: limit + PAGE_SIZE })}
                  >
                    Xem thêm {Math.min(PAGE_SIZE, board.data.length - limit)} kèo
                  </button>
                </div>
              )}
            </>
          )}
        </>
      )}
    </section>
  )
}

/** NFR-05: every filter has a visible label and is a native, keyboard-operable control. */
function Filters({ filters, onChange }: { filters: BoardFilters; onChange: (changes: Partial<BoardFilters>) => void }) {
  const venue = useApiData('venue', fetchVenue) // only for the hours offered
  const today = venueToday()
  const fromTimes = startTimes(venue.data, filters.startFrom)
  const toTimes = startTimes(venue.data, filters.startTo).filter(
    (time) => !filters.startFrom || time >= filters.startFrom,
  )
  const sortValue = `${filters.sort}-${filters.order}`
  // Phones: the filters fold behind one button, so the posts start on the first screen.
  const [open, setOpen] = useState(false)
  const active = [filters.date, filters.startFrom, filters.startTo, filters.skill].filter((value) => value !== null).length

  return (
    <>
      <button
        type="button"
        className="button button--ghost filters-toggle"
        aria-expanded={open}
        aria-controls="board-filters"
        onClick={() => setOpen(!open)}
      >
        Bộ lọc và sắp xếp{active ? ` (${active})` : ''}
      </button>
      <div
        id="board-filters"
        className={'filters filters--board' + (open ? ' filters--open' : '')}
        role="search"
        aria-label="Lọc và sắp xếp kèo"
      >
        <div className="field">
          <label htmlFor="board-date" className="field__label">
            Ngày
          </label>
          <DateInput
            id="board-date"
            value={filters.date ?? ''}
            emptyLabel="Mọi ngày"
            min={today}
            aria-describedby="board-date-hint"
            onChange={(event) => {
              const value = event.target.value
              if (value === '') onChange({ date: null })
              else if (isIsoDate(value)) onChange({ date: value })
            }}
          />
          <p id="board-date-hint" className="field__hint">
            {filters.date ? (
              <>
                {dateLabel(filters.date)} ·{' '}
                <button type="button" className="link-button" onClick={() => onChange({ date: null })}>
                  Mọi ngày
                </button>
              </>
            ) : (
              'Mọi ngày sắp tới'
            )}
          </p>
        </div>

        <SelectField
          id="board-from"
          label="Giờ bắt đầu từ"
          value={filters.startFrom ?? ''}
          onChange={(event) => {
            const startFrom = event.target.value || null
            const keepEnd = !startFrom || !filters.startTo || filters.startTo >= startFrom
            onChange({ startFrom, startTo: keepEnd ? filters.startTo : null })
          }}
        >
          <option value="">Mọi giờ</option>
          {fromTimes.map((time) => (
            <option key={time} value={time}>
              {time}
            </option>
          ))}
        </SelectField>

        <SelectField
          id="board-to"
          label="Giờ bắt đầu đến"
          value={filters.startTo ?? ''}
          onChange={(event) => onChange({ startTo: event.target.value || null })}
        >
          <option value="">Mọi giờ</option>
          {toTimes.map((time) => (
            <option key={time} value={time}>
              {time}
            </option>
          ))}
        </SelectField>

        <SelectField
          id="board-skill"
          label="Trình độ"
          hint={SELF_REPORTED_NOTE}
          value={filters.skill ?? ''}
          onChange={(event) =>
            onChange({ skill: SKILL_LEVELS.find((level) => String(level.value) === event.target.value)?.value ?? null })
          }
        >
          <option value="">Mọi trình độ</option>
          {SKILL_LEVELS.map((level) => (
            <option key={level.value} value={level.value}>
              {skillOptionLabel(level.value)}
            </option>
          ))}
        </SelectField>

        <SelectField
          id="board-sort"
          label="Sắp xếp"
          value={sortValue}
          onChange={(event) => {
            const option = SORT_OPTIONS.find((item) => item.value === event.target.value)
            if (option) onChange({ sort: option.sort, order: option.order })
          }}
        >
          {SORT_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </SelectField>
      </div>
    </>
  )
}
