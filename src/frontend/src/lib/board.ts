import type { SkillLevel } from '../api/accounts'
import type { Venue } from '../api/courts'
import { isIsoDate } from './format'

// The filters and the order of M-01 (UC-09; FR-37, FR-38). They live in the URL, with the same
// names as GET /posts, so a reload, Back or a shared link shows the same board. The server
// filters and sorts; this file only reads and writes the choices.

export type BoardSort = 'start' | 'skill'
export type SortOrder = 'asc' | 'desc'

export type BoardFilters = {
  skill: SkillLevel | null
  date: string | null // YYYY-MM-DD, venue time; null: every coming day
  startFrom: string | null // "HH:MM", included
  startTo: string | null // "HH:MM", included
  sort: BoardSort
  order: SortOrder
}

export const SORT_OPTIONS: ReadonlyArray<{ value: string; label: string; sort: BoardSort; order: SortOrder }> = [
  { value: 'start-asc', label: 'Giờ chơi: sớm nhất trước', sort: 'start', order: 'asc' },
  { value: 'start-desc', label: 'Giờ chơi: muộn nhất trước', sort: 'start', order: 'desc' },
  { value: 'skill-asc', label: 'Trình độ: thấp đến cao', sort: 'skill', order: 'asc' },
  { value: 'skill-desc', label: 'Trình độ: cao đến thấp', sort: 'skill', order: 'desc' },
]

const TIME_OF_DAY = /^([01]\d|2[0-3]):[0-5]\d$/

function readSkill(value: string | null): SkillLevel | null {
  return value && /^[1-5]$/.test(value) ? (Number(value) as SkillLevel) : null
}

function readTime(value: string | null): string | null {
  return value && TIME_OF_DAY.test(value) ? value : null
}

/** The choices written in the URL; anything unreadable counts as "not chosen". */
export function readFilters(params: URLSearchParams): BoardFilters {
  const date = params.get('date')
  const startFrom = readTime(params.get('start_from'))
  const startTo = readTime(params.get('start_to'))
  return {
    skill: readSkill(params.get('skill')),
    date: isIsoDate(date) ? date : null,
    startFrom,
    // A range that ends before it begins is not offered by the page; ignore its end.
    startTo: startFrom && startTo && startTo < startFrom ? null : startTo,
    sort: params.get('sort') === 'skill' ? 'skill' : 'start',
    order: params.get('order') === 'desc' ? 'desc' : 'asc',
  }
}

/** The URL (and API) parameters of these choices; defaults are left out. */
export function filterParams(filters: BoardFilters): URLSearchParams {
  const params = new URLSearchParams()
  if (filters.date) params.set('date', filters.date)
  if (filters.startFrom) params.set('start_from', filters.startFrom)
  if (filters.startTo) params.set('start_to', filters.startTo)
  if (filters.skill) params.set('skill', String(filters.skill))
  if (filters.sort !== 'start') params.set('sort', filters.sort)
  if (filters.order !== 'asc') params.set('order', filters.order)
  return params
}

/** Whether any filter narrows the board (the order alone does not). */
export function hasFilters(filters: BoardFilters): boolean {
  return Boolean(filters.skill || filters.date || filters.startFrom || filters.startTo)
}

/** The whole hours a session can start at, from the venue's opening hours (the whole day until
    they are known). A time from the URL stays selectable. */
export function startTimes(venue: Venue | null, selected: string | null): string[] {
  const first = venue ? Number(venue.opening_time.slice(0, 2)) : 0
  const last = venue ? Number(venue.closing_time.slice(0, 2)) - 1 : 23
  const times: string[] = []
  for (let hour = first; hour <= last; hour += 1) times.push(`${String(hour).padStart(2, '0')}:00`)
  if (selected && !times.includes(selected)) times.push(selected)
  return times.sort()
}

/** "Mức 2–4", or "Mức 3" for one level. */
export function shortSkillRange(low: SkillLevel, high: SkillLevel): string {
  return low === high ? `Mức ${low}` : `Mức ${low}–${high}`
}
