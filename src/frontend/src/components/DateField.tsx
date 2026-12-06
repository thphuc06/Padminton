import { addDays, dateLabel, isIsoDate } from '../lib/format'
import { ChevronLeftIcon, ChevronRightIcon } from './Icons'

/**
 * The "Ngày" picker of G-01 and G-02: a native date input (keyboard and screen-reader friendly
 * in every target browser) with previous/next-day buttons. Dates are venue dates (YYYY-MM-DD).
 */
export function DateField({
  id,
  value,
  today,
  allowPast = false,
  onChange,
}: {
  id: string
  value: string
  /** Earliest date offered by the picker and the buttons (today at the venue). */
  today: string
  allowPast?: boolean
  onChange: (date: string) => void
}) {
  const hintId = `${id}-hint`
  const atStart = !allowPast && value <= today
  return (
    <div className="field date-field">
      <label htmlFor={id} className="field__label">
        Ngày
      </label>
      <div className="date-field__row">
        <button
          type="button"
          className="icon-button"
          onClick={() => onChange(addDays(value, -1))}
          disabled={atStart}
          aria-label="Ngày trước"
        >
          <ChevronLeftIcon />
        </button>
        <input
          id={id}
          type="date"
          className="input"
          value={value}
          min={allowPast ? undefined : today}
          aria-describedby={hintId}
          onChange={(event) => {
            if (isIsoDate(event.target.value)) onChange(event.target.value)
          }}
        />
        <button
          type="button"
          className="icon-button"
          onClick={() => onChange(addDays(value, 1))}
          aria-label="Ngày sau"
        >
          <ChevronRightIcon />
        </button>
      </div>
      <p id={hintId} className="field__hint">
        {value === today ? 'Hôm nay, ' : ''}
        {dateLabel(value)}
      </p>
    </div>
  )
}
