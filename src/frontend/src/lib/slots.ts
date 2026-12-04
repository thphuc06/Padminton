import type { Slot } from '../api/courts'
import { timeOf } from './format'

// Slot labels (FR-09) and the selection of consecutive slots on G-02 (FR-10, BR-03).

export type SlotTone = 'available' | 'held' | 'booked' | 'off'

export type SlotLabel = { text: string; tone: SlotTone }

/**
 * The one Vietnamese label of a slot. A held slot names its kind of claim (FR-09, AC-07) but
 * never who holds it (BR-16): the API does not even send an owner.
 */
export function slotLabel(slot: Slot): SlotLabel {
  switch (slot.status) {
    case 'available':
      return { text: 'Còn trống', tone: 'available' }
    case 'booked':
      return { text: 'Đã đặt', tone: 'booked' }
    case 'held':
      return slot.held_kind === 'soft_lock'
        ? { text: 'Đang được đặt', tone: 'held' }
        : { text: 'Giữ cho kèo', tone: 'held' }
    case 'unavailable':
      return slot.unavailable_reason === 'suspended'
        ? { text: 'Tạm ngưng', tone: 'off' }
        : { text: 'Đã qua', tone: 'off' }
  }
}

/** Inclusive indexes of consecutive selected slots. */
export type SlotRange = { first: number; last: number }

function allAvailable(slots: readonly Slot[], first: number, last: number): boolean {
  for (let i = first; i <= last; i += 1) {
    if (slots[i]?.status !== 'available') return false
  }
  return true
}

/**
 * The new selection after the user activates slot `index` (only Available slots can be chosen):
 * - nothing selected: select that slot;
 * - the first or last selected slot: remove it from the selection;
 * - a slot inside the selection: start again from that slot;
 * - a slot before or after the selection: extend up to it when every slot in between is
 *   Available (one interval, BR-03), otherwise start again from that slot.
 */
export function toggleSlot(slots: readonly Slot[], range: SlotRange | null, index: number): SlotRange | null {
  if (slots[index]?.status !== 'available') return range
  if (!range) return { first: index, last: index }
  const { first, last } = range
  if (index === first && index === last) return null
  if (index === first) return { first: first + 1, last }
  if (index === last) return { first, last: last - 1 }
  if (index > first && index < last) return { first: index, last: index }
  if (index < first) return allAvailable(slots, index, first - 1) ? { first: index, last } : { first: index, last: index }
  return allAvailable(slots, last + 1, index) ? { first, last: index } : { first: index, last: index }
}

/** The range written in the URL as from=HH:MM&to=HH:MM, or null when it matches no slots. */
export function findRange(slots: readonly Slot[], from: string | null, to: string | null): SlotRange | null {
  if (!from || !to) return null
  const first = slots.findIndex((slot) => timeOf(slot.start) === from)
  const last = slots.findIndex((slot) => timeOf(slot.end) === to)
  if (first < 0 || last < 0 || first > last) return null
  return { first, last }
}

/** Whether the selection can still be booked: every slot in it is Available right now. */
export function isRangeAvailable(slots: readonly Slot[], range: SlotRange): boolean {
  return allAvailable(slots, range.first, range.last)
}

export function rangeTotal(slots: readonly Slot[], range: SlotRange): number {
  let total = 0
  for (let i = range.first; i <= range.last; i += 1) total += slots[i].price
  return total
}
