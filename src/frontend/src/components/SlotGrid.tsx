import { useRef, useState, type KeyboardEvent, type ReactNode } from 'react'

import type { Slot } from '../api/courts'
import { formatVnd, timeOf } from '../lib/format'
import { slotLabel, type SlotRange, type SlotTone } from '../lib/slots'
import { BanIcon, CheckCircleIcon, ClockIcon, LockIcon } from './Icons'

const TONE_ICON: Record<SlotTone | 'selected', (props: { className?: string }) => ReactNode> = {
  available: CheckCircleIcon,
  selected: CheckCircleIcon,
  held: ClockIcon,
  booked: LockIcon,
  off: BanIcon,
}

/** The key of the slot labels (NFR-05: every state has an icon and a text, not colour alone). */
export function SlotLegend({ selectable }: { selectable: boolean }) {
  const items: Array<{ tone: SlotTone | 'selected'; text: string }> = [
    { tone: 'available', text: 'Còn trống' },
    ...(selectable ? [{ tone: 'selected' as const, text: 'Đang chọn' }] : []),
    { tone: 'held', text: 'Đang giữ: giữ cho kèo / đang được đặt' },
    { tone: 'booked', text: 'Đã đặt' },
    { tone: 'off', text: 'Đã qua / tạm ngưng' },
  ]
  return (
    <ul className="slot-legend" aria-label="Chú thích trạng thái">
      {items.map(({ tone, text }) => {
        const Icon = TONE_ICON[tone]
        return (
          <li key={tone} className={`slot-legend__item slot-legend__item--${tone}`}>
            <Icon className="slot-legend__icon" />
            {text}
          </li>
        )
      })}
    </ul>
  )
}

function columnsOf(grid: HTMLElement | null): number {
  if (!grid) return 1
  return Math.max(1, getComputedStyle(grid).gridTemplateColumns.split(' ').filter(Boolean).length)
}

/**
 * The daily slots of one court on G-02 (UC-04, FR-09). Each slot is one button in a single tab
 * stop (roving tabindex): Tab enters the grid, the arrow keys, Home and End move, Space or Enter
 * chooses an Available slot or explains a Held one (UC-04 A2). Booked and past slots stay
 * focusable so their label can be read, but do nothing.
 */
export function SlotGrid({
  label,
  slots,
  selection,
  selectable,
  onToggle,
  onHeld,
}: {
  label: string
  slots: readonly Slot[]
  selection: SlotRange | null
  selectable: boolean
  onToggle: (index: number) => void
  onHeld: (slot: Slot) => void
}) {
  const gridRef = useRef<HTMLDivElement>(null)
  const buttons = useRef<Array<HTMLButtonElement | null>>([])
  const firstUseful = slots.findIndex((slot) => slot.status === 'available' || slot.status === 'held')
  const [focusIndex, setFocusIndex] = useState<number | null>(null)
  const active = Math.min(focusIndex ?? selection?.first ?? Math.max(firstUseful, 0), slots.length - 1)

  function moveFocus(index: number) {
    const target = Math.max(0, Math.min(index, slots.length - 1))
    setFocusIndex(target)
    buttons.current[target]?.focus()
  }

  function handleKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    const columns = columnsOf(gridRef.current)
    const moves: Record<string, number> = {
      ArrowRight: active + 1,
      ArrowLeft: active - 1,
      ArrowDown: active + columns,
      ArrowUp: active - columns,
      Home: 0,
      End: slots.length - 1,
    }
    if (event.key in moves) {
      event.preventDefault()
      moveFocus(moves[event.key])
    }
  }

  return (
    <div ref={gridRef} className="slot-grid" role="group" aria-label={label} onKeyDown={handleKeyDown}>
      {slots.map((slot, index) => {
        const selected = selection !== null && index >= selection.first && index <= selection.last
        const { text, tone } = slotLabel(slot)
        const shownTone = selected ? 'selected' : tone
        const Icon = TONE_ICON[shownTone]
        const choosable = selectable && slot.status === 'available'
        const held = slot.status === 'held'
        return (
          <button
            key={slot.start}
            ref={(element) => {
              buttons.current[index] = element
            }}
            type="button"
            className={`slot slot--${shownTone}`}
            tabIndex={index === active ? 0 : -1}
            aria-pressed={choosable ? selected : undefined}
            aria-haspopup={held ? 'dialog' : undefined}
            aria-disabled={!choosable && !held ? true : undefined}
            onFocus={() => setFocusIndex(index)}
            onClick={() => {
              if (choosable) onToggle(index)
              else if (held) onHeld(slot)
            }}
          >
            <span className="slot__time">
              {timeOf(slot.start)}–{timeOf(slot.end)}
            </span>
            <span className="slot__state">
              <Icon className="slot__icon" />
              {selected ? 'Đang chọn' : text}
            </span>
            <span className="slot__price">{formatVnd(slot.price)}</span>
          </button>
        )
      })}
    </div>
  )
}
