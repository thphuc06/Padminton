import type { ComponentProps, ReactNode } from 'react'

import { DateInput } from './DateInput'

type FieldFrameProps = {
  id: string
  label: string
  required?: boolean
  hint?: ReactNode
  error?: string
  children: (describedBy: string | undefined) => ReactNode
}

/**
 * Label, hint and error of one form control (NFR-05: every input has a visible label; errors
 * are announced and shown with an icon and text, not with colour alone).
 */
function FieldFrame({ id, label, required, hint, error, children }: FieldFrameProps) {
  const hintId = hint ? `${id}-hint` : undefined
  const errorId = error ? `${id}-error` : undefined
  const describedBy = [errorId, hintId].filter(Boolean).join(' ') || undefined
  return (
    <div className={`field${error ? ' field--invalid' : ''}`}>
      <label htmlFor={id} className="field__label">
        {label}
        {required && (
          <span className="field__required" aria-hidden="true">
            {' '}
            *
          </span>
        )}
      </label>
      {children(describedBy)}
      {error && (
        <p id={errorId} className="field__error">
          <span aria-hidden="true">⚠ </span>
          {error}
        </p>
      )}
      {hint && (
        <p id={hintId} className="field__hint">
          {hint}
        </p>
      )}
    </div>
  )
}

// ComponentProps includes `ref` (React 19 passes it as a normal prop), used to focus a field.
type TextFieldProps = Omit<ComponentProps<'input'>, 'id'> & {
  id: string
  label: string
  hint?: ReactNode
  error?: string
}

export function TextField({ id, label, hint, error, required, ...input }: TextFieldProps) {
  if (input.type === 'date') {
    // Shown as dd/mm/yyyy whatever the browser's locale (DateInput).
    const { value, ...rest } = input
    delete rest.type
    return (
      <FieldFrame id={id} label={label} required={required} hint={hint} error={error}>
        {(describedBy) => (
          <DateInput
            id={id}
            name={id}
            aria-required={required || undefined}
            aria-invalid={error ? true : undefined}
            aria-describedby={describedBy}
            {...rest}
            value={String(value ?? '')}
          />
        )}
      </FieldFrame>
    )
  }
  return (
    <FieldFrame id={id} label={label} required={required} hint={hint} error={error}>
      {(describedBy) => (
        <input
          id={id}
          name={id}
          className="input"
          aria-required={required || undefined}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          {...input}
        />
      )}
    </FieldFrame>
  )
}

type SelectFieldProps = Omit<ComponentProps<'select'>, 'id'> & {
  id: string
  label: string
  hint?: ReactNode
  error?: string
  children: ReactNode
}

export function SelectField({ id, label, hint, error, required, children, ...select }: SelectFieldProps) {
  return (
    <FieldFrame id={id} label={label} required={required} hint={hint} error={error}>
      {(describedBy) => (
        <select
          id={id}
          name={id}
          className="input"
          aria-required={required || undefined}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          {...select}
        >
          {children}
        </select>
      )}
    </FieldFrame>
  )
}

type TextAreaFieldProps = Omit<ComponentProps<'textarea'>, 'id'> & {
  id: string
  label: string
  hint?: ReactNode
  error?: string
}

export function TextAreaField({ id, label, hint, error, required, ...textarea }: TextAreaFieldProps) {
  return (
    <FieldFrame id={id} label={label} required={required} hint={hint} error={error}>
      {(describedBy) => (
        <textarea
          id={id}
          name={id}
          className="input input--textarea"
          aria-required={required || undefined}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          {...textarea}
        />
      )}
    </FieldFrame>
  )
}

/** A form-level message: role="alert" for errors, role="status" for success. */
export function FormMessage({ kind, children }: { kind: 'error' | 'success'; children: ReactNode }) {
  return (
    <div className={`form-message form-message--${kind}`} role={kind === 'error' ? 'alert' : 'status'}>
      <span aria-hidden="true">{kind === 'error' ? '⚠' : '✓'} </span>
      {children}
    </div>
  )
}
