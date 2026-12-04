import { useCallback, useRef } from 'react'

/**
 * Remember the controls of a form by field name, so the page can move the focus to the first
 * invalid field after a check (NFR-05). Child components only call `register` from a ref.
 */
export function useFieldFocus<F extends string>() {
  const controls = useRef<Partial<Record<F, HTMLElement | null>>>({})
  const register = useCallback((field: F, element: HTMLElement | null) => {
    controls.current[field] = element
  }, [])
  const focus = useCallback((field: F) => {
    controls.current[field]?.focus()
  }, [])
  return { register, focus }
}
