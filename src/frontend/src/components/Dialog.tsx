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
  children,
}: {
  open: boolean
  onClose: () => void
  title: string
  children: ReactNode
}) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()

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
      className="dialog"
      aria-labelledby={titleId}
      onClose={onClose}
      onClick={(event) => {
        // A click on the backdrop (outside the panel) closes the dialog.
        if (event.target === event.currentTarget) onClose()
      }}
    >
      {open && (
        <div className="dialog__panel">
          <div className="dialog__head">
            <h2 id={titleId} className="dialog__title">
              {title}
            </h2>
            <button type="button" className="dialog__close" onClick={onClose}>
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
