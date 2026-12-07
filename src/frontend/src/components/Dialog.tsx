import { useEffect, useId, useRef, type ReactNode } from 'react'

import { CloseIcon } from './Icons'

/**
 * A modal dialog on the native <dialog> element (G-02 held-slot modal, G-03 sign-in modal).
 * showModal() makes the rest of the page inert, Escape closes it, and the browser returns focus
 * to the control that opened it (WCAG 2.1.2, 2.4.3). The control marked data-autofocus gets the
 * focus when it opens (G-03: "Đăng nhập").
 */
export function Dialog({
  open,
  onClose,
  title,
  wide = false,
  locked = false,
  children,
}: {
  open: boolean
  onClose: () => void
  title: string
  /** A wider panel for a form (M-04 Edit match). */
  wide?: boolean
  /**
   * While a request of the dialog runs (M-04 saving an edit): Escape, the backdrop and "Đóng" do
   * not close it, so the user sees the result and keeps the form if the request fails.
   */
  locked?: boolean
  children: ReactNode
}) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()
  // Where the last press started: a drag that starts in a field and ends on the backdrop (e.g.
  // selecting text in the Edit match form) fires its click on the dialog, and must not close it.
  const pressedBackdrop = useRef(false)

  useEffect(() => {
    const dialog = ref.current
    if (!dialog) return
    if (open && !dialog.open) {
      dialog.showModal()
      dialog.querySelector<HTMLElement>('[data-autofocus]')?.focus()
    }
    if (!open && dialog.open) dialog.close()
  }, [open])

  return (
    <dialog
      ref={ref}
      className={wide ? 'dialog dialog--wide' : 'dialog'}
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault()
        if (!locked) onClose()
      }}
      onClose={() => {
        // A browser may close the dialog anyway on a repeated Escape (the cancel event cannot
        // always be prevented); a locked dialog that should stay open is shown again.
        const dialog = ref.current
        if (locked && open && dialog && !dialog.open) {
          dialog.showModal()
          return
        }
        onClose()
      }}
      onPointerDown={(event) => {
        pressedBackdrop.current = event.target === event.currentTarget
      }}
      onClick={(event) => {
        // A click on the backdrop (outside the panel) closes the dialog, if it started there.
        const fromBackdrop = pressedBackdrop.current
        pressedBackdrop.current = false
        if (event.target === event.currentTarget && fromBackdrop && !locked) onClose()
      }}
    >
      {open && (
        <div className="dialog__panel">
          <div className="dialog__head">
            <h2 id={titleId} className="dialog__title">
              {title}
            </h2>
            <button type="button" className="dialog__close" onClick={onClose} disabled={locked}>
              <CloseIcon />
              <span>Đóng</span>
            </button>
          </div>
          {children}
        </div>
      )}
    </dialog>
  )
}
