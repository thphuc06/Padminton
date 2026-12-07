import { useCallback, useEffect, useRef, useState, type ComponentProps, type Ref } from 'react'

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
  ref,
  onPointerDown,
  onClick,
  onKeyDown,
  ...input
}: DateInputProps) {
  const element = useRef<HTMLInputElement | null>(null)
  const pointer = useRef(false)
  const [typing, setTyping] = useState(false)
  const text = shownDate(value)

  const setRef = useCallback((node: HTMLInputElement | null) => {
    element.current = node
    if (typeof ref === 'function') ref(node)
    else if (ref) (ref as { current: HTMLInputElement | null }).current = node
  }, [ref])

  // Native focus and blur listeners: WebKit fires only `focus` (no `focusin`, which React's
  // onFocus listens to) when a date input is reached with Tab.
  useEffect(() => {
    const node = element.current
    if (!node) return
    const focus = () => {
      if (!pointer.current) setTyping(true) // reached with Tab: show the native fields to type in
    }
    const blur = () => {
      pointer.current = false
      setTyping(false)
    }
    node.addEventListener('focus', focus)
    node.addEventListener('blur', blur)
    return () => {
      node.removeEventListener('focus', focus)
      node.removeEventListener('blur', blur)
    }
  }, [])

  return (
    <span className={'date-input' + (typing ? ' date-input--typing' : '') + (disabled ? ' date-input--disabled' : '')}>
      <span className={'input date-input__shown' + (text ? '' : ' date-input__shown--empty')} aria-hidden="true">
        <span className="date-input__text">{text || emptyLabel}</span>
        <CalendarIcon className="date-input__icon" />
      </span>
      <input
        {...input}
        ref={setRef as Ref<HTMLInputElement>}
        type="date"
        value={value}
        disabled={disabled}
        className={'input date-input__native' + (className ? ' ' + className : '')}
        onPointerDown={(event) => {
          pointer.current = true
          onPointerDown?.(event)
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
