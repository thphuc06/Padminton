import { useEffect, useId, useRef } from 'react'

import type { PostImage } from '../api/posts'
import { imageUrl } from '../lib/posts'
import { MAX_IMAGES } from '../lib/validation'
import { ImageIcon, PlusIcon, TrashIcon, UndoIcon } from './Icons'

/**
 * A chosen file shown before upload. The object URL is created and revoked in the effect (also
 * under StrictMode's second run), so a preview never outlives its file.
 */
function FilePreview({ file, alt }: { file: File; alt: string }) {
  const ref = useRef<HTMLImageElement>(null)
  useEffect(() => {
    const url = URL.createObjectURL(file)
    if (ref.current) ref.current.src = url
    return () => URL.revokeObjectURL(url)
  }, [file])
  return <img ref={ref} alt={alt} className="image-picker__img" />
}

/**
 * Images of a post (BR-17, NFR-03): up to three JPG or PNG files of at most 5 MB each. On an edit
 * the stored images are listed first; one marked for removal stays visible until the edit is
 * saved and can be kept again. New files are previewed in the browser and only uploaded when
 * the form is sent.
 */
export function ImagePicker({
  id,
  stored = [],
  removedIds,
  onToggleStored,
  files,
  onAdd,
  onRemove,
  error,
  disabled = false,
}: {
  id: string
  stored?: readonly PostImage[]
  removedIds?: ReadonlySet<number>
  onToggleStored?: (imageId: number) => void
  files: readonly File[]
  onAdd: (files: File[]) => void
  onRemove: (index: number) => void
  error?: string
  disabled?: boolean
}) {
  const inputRef = useRef<HTMLInputElement>(null)
  const hintId = useId()
  const errorId = useId()
  const kept = stored.filter((image) => !removedIds?.has(image.id)).length
  const count = kept + files.length
  const full = count >= MAX_IMAGES

  return (
    <fieldset
      className={`field image-picker${error ? ' field--invalid' : ''}`}
      aria-describedby={[error ? errorId : null, hintId].filter(Boolean).join(' ')}
    >
      <legend className="field__label">Ảnh minh họa (không bắt buộc)</legend>

      {(stored.length > 0 || files.length > 0) && (
        <ul className="image-picker__list">
          {stored.map((image, index) => {
            const removed = removedIds?.has(image.id) ?? false
            return (
              <li key={image.id} className={`image-picker__item${removed ? ' image-picker__item--removed' : ''}`}>
                <img src={imageUrl(image.path)} alt={`Ảnh ${index + 1} đã đăng`} className="image-picker__img" />
                {removed && <span className="image-picker__tag">Sẽ bị xoá khi lưu</span>}
                <button
                  type="button"
                  className="image-picker__action"
                  disabled={disabled || (removed && full)}
                  onClick={() => onToggleStored?.(image.id)}
                >
                  {removed ? <UndoIcon className="inline-icon" /> : <TrashIcon className="inline-icon" />}
                  {removed ? 'Giữ lại' : 'Xoá'}
                  <span className="visually-hidden"> ảnh {index + 1} đã đăng</span>
                </button>
              </li>
            )
          })}
          {files.map((file, index) => (
            <li key={`${file.name}:${file.size}:${file.lastModified}:${index}`} className="image-picker__item">
              <FilePreview file={file} alt={`Ảnh mới ${index + 1}: ${file.name}`} />
              <span className="image-picker__tag image-picker__tag--new">Ảnh mới</span>
              <button
                type="button"
                className="image-picker__action"
                disabled={disabled}
                onClick={() => onRemove(index)}
              >
                <TrashIcon className="inline-icon" />
                Bỏ<span className="visually-hidden"> ảnh mới {index + 1}</span>
              </button>
            </li>
          ))}
        </ul>
      )}

      <div className="image-picker__add">
        <button
          type="button"
          className="button button--ghost"
          disabled={disabled || full}
          onClick={() => inputRef.current?.click()}
        >
          {count === 0 ? <ImageIcon className="inline-icon" /> : <PlusIcon className="inline-icon" />}
          {count === 0 ? 'Chọn ảnh' : 'Thêm ảnh'}
        </button>
        <span className="muted image-picker__count" aria-live="polite">
          {count}/{MAX_IMAGES} ảnh
        </span>
      </div>
      {/* The button above opens the file chooser; the input itself is not a separate tab stop. */}
      <input
        ref={inputRef}
        id={id}
        type="file"
        accept="image/jpeg,image/png"
        multiple
        className="visually-hidden"
        tabIndex={-1}
        aria-hidden="true"
        onChange={(event) => {
          const chosen = Array.from(event.target.files ?? [])
          event.target.value = '' // the same file can be chosen again after removing it
          if (chosen.length > 0) onAdd(chosen)
        }}
      />

      {error && (
        <p id={errorId} className="field__error" role="alert">
          <span aria-hidden="true">⚠ </span>
          {error}
        </p>
      )}
      <p id={hintId} className="field__hint">
        Tối đa {MAX_IMAGES} ảnh JPG hoặc PNG, mỗi ảnh không quá 5 MB.
      </p>
    </fieldset>
  )
}
