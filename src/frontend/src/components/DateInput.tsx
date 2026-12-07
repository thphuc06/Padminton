import { useRef, useState, type ComponentProps } from 'react'

import { CalendarIcon } from './Icons'

/** "07/12/2026" for "2026-12-07": day first, as Vietnamese users read dates. */
function shownDate(value: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value)
  return match ? `${match[3]}/${match[2]}/${match[1]}` : ''
}

type DateInputProps = Omit<ComponentProps<'input'>, 'type' | 'value'> & {
  value: string
  /** Shown while no date is chosen, e.g. "Mọi ngày" on the board. */
  emptyLabel?: string
}

/**
 * A native date input shown as dd/mm/yyyy. Browsers format `<input type="date">` by their own
 * locale (12/07/2026 for 7 December in an English browser), so the real input lies transparent
 * over a dd/mm/yyyy text. It keeps its label, value, validation and screen-reader behaviour; a
 * click opens the browser's calendar, and keyboard users get the native input back to type in.
 */
export function DateInput({
  value,
  emptyLabel = 'Chọn ngày',
  className,
  disabled,
  onPointerDown,
  onFocus,
  onBlur,
  onClick,
  onKeyDown,
  ...input
}: DateInputProps) {
  const pointer = useRef(false)
  const [typing, setTyping] = useState(false)
  const text = shownDate(value)
  return (
    <span className={'date-input' + (typing ? ' date-input--typing' : '') + (disabled ? ' date-input--disabled' : '')}>
      <span className={'input date-input__shown' + (text ? '' : ' date-input__shown--empty')} aria-hidden="true">
        <span className="date-input__text">{text || emptyLabel}</span>
        <CalendarIcon className="date-input__icon" />
      </span>
      <input
        {...input}
        type="date"
        value={value}
        disabled={disabled}
        className={'input date-input__native' + (className ? ' ' + className : '')}
        onPointerDown={(event) => {
          pointer.current = true
          onPointerDown?.(event)
        }}
        onFocus={(event) => {
          if (!pointer.current) setTyping(true) // reached with Tab: show the native fields to type in
          onFocus?.(event)
        }}
        onBlur={(event) => {
          pointer.current = false
          setTyping(false)
          onBlur?.(event)
        }}
        onClick={(event) => {
          try {
            event.currentTarget.showPicker?.()
          } catch {
            // Not supported, or the browser opened its calendar itself.
          }
          onClick?.(event)
        }}
        onKeyDown={(event) => {
          if (!['Tab', 'Escape', 'Enter'].includes(event.key)) setTyping(true)
          onKeyDown?.(event)
        }}
      />
    </span>
  )
}
