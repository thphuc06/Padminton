import type { PostField, PostFieldValues } from '../api/posts'
import { SELF_REPORTED_NOTE, SKILL_LEVELS, skillOptionLabel } from '../lib/skills'
import {
  charCount,
  DESCRIPTION_MAX,
  descriptionLength,
  HEADCOUNT_MAX,
  headcountCode,
  TITLE_MAX,
} from '../lib/validation'
import { SelectField, TextAreaField, TextField } from './Field'

/**
 * The fields a host enters (FR-30, UC-08 step 1, UC-18 step 1): title, description, accepted
 * skill range, h and a. Shared by M-03 and the Edit match modal of M-04. N = h + a is shown as
 * soon as both numbers are valid (BR-10).
 */
export function PostFields({
  idPrefix,
  values,
  errors,
  onChange,
  register,
  approved,
  disabled = false,
}: {
  idPrefix: string
  values: PostFieldValues
  errors: Partial<Record<string, string>>
  onChange: (field: PostField, value: string) => void
  /** Receives each control, so the page can focus the first invalid one (useFieldFocus). */
  register: (field: PostField, element: HTMLElement | null) => void
  /** q of a stored post: a cannot go below it (BR-22). */
  approved?: number
  disabled?: boolean
}) {
  const id = (field: PostField) => `${idPrefix}-${field.replaceAll('_', '-')}`
  const titleLength = charCount(values.title.trim())
  // Counted as the server counts it: a line break is sent as CR LF (two characters).
  const descriptionCount = descriptionLength(values.description)
  const hasLineBreaks = /[\r\n]/.test(values.description)
  const total =
    headcountCode(values.host_group_headcount) || headcountCode(values.additional_places)
      ? null
      : Number(values.host_group_headcount) + Number(values.additional_places)

  return (
    <>
      <TextField
        ref={(element) => register('title', element)}
        id={id('title')}
        label="Tiêu đề"
        required
        autoComplete="off"
        placeholder="Ví dụ: Đánh đôi tối thứ Sáu, vui vẻ là chính"
        value={values.title}
        error={errors.title}
        hint={`${titleLength}/${TITLE_MAX} ký tự`}
        disabled={disabled}
        onChange={(event) => onChange('title', event.target.value)}
      />

      <TextAreaField
        ref={(element) => register('description', element)}
        id={id('description')}
        label="Mô tả (không bắt buộc)"
        rows={4}
        placeholder="Lối chơi, yêu cầu mang cầu, chia tiền sân…"
        value={values.description}
        error={errors.description}
        hint={`${descriptionCount}/${DESCRIPTION_MAX} ký tự${hasLineBreaks ? ' (mỗi lần xuống dòng tính 2 ký tự)' : ''}`}
        disabled={disabled}
        onChange={(event) => onChange('description', event.target.value)}
      />

      <fieldset className="field-group">
        <legend className="field-group__legend">Trình độ nhận vào</legend>
        <div className="field-group__row">
          <SelectField
            ref={(element) => register('skill_min', element)}
            id={id('skill_min')}
            label="Từ mức"
            required
            value={values.skill_min}
            error={errors.skill_min}
            disabled={disabled}
            onChange={(event) => onChange('skill_min', event.target.value)}
          >
            <option value="">Chọn mức thấp nhất</option>
            {SKILL_LEVELS.map((level) => (
              <option key={level.value} value={level.value}>
                {skillOptionLabel(level.value)}
              </option>
            ))}
          </SelectField>
          <SelectField
            ref={(element) => register('skill_max', element)}
            id={id('skill_max')}
            label="Đến mức"
            required
            value={values.skill_max}
            error={errors.skill_max}
            disabled={disabled}
            onChange={(event) => onChange('skill_max', event.target.value)}
          >
            <option value="">Chọn mức cao nhất</option>
            {SKILL_LEVELS.map((level) => (
              <option key={level.value} value={level.value}>
                {skillOptionLabel(level.value)}
              </option>
            ))}
          </SelectField>
        </div>
        <p className="field__hint">
          Gồm cả hai mức đã chọn. Trình độ của người chơi là {SELF_REPORTED_NOTE.toLocaleLowerCase('vi-VN')}.
        </p>
      </fieldset>

      <fieldset className="field-group">
        <legend className="field-group__legend">Số người</legend>
        <div className="field-group__row">
          <TextField
            ref={(element) => register('host_group_headcount', element)}
            id={id('host_group_headcount')}
            label="Nhóm của bạn"
            required
            type="number"
            inputMode="numeric"
            min={1}
            max={HEADCOUNT_MAX}
            step={1}
            value={values.host_group_headcount}
            error={errors.host_group_headcount}
            hint="Số người đã có, gồm cả bạn"
            disabled={disabled}
            onChange={(event) => onChange('host_group_headcount', event.target.value)}
          />
          <TextField
            ref={(element) => register('additional_places', element)}
            id={id('additional_places')}
            label="Cần tuyển thêm"
            required
            type="number"
            inputMode="numeric"
            min={Math.max(1, approved ?? 0)}
            max={HEADCOUNT_MAX}
            step={1}
            value={values.additional_places}
            error={errors.additional_places}
            hint={
              approved
                ? `Đã duyệt ${approved} người: không được ít hơn ${approved}`
                : 'Số chỗ trống bạn muốn tìm người'
            }
            disabled={disabled}
            onChange={(event) => onChange('additional_places', event.target.value)}
          />
        </div>
        <p className="post-total" aria-live="polite">
          Tổng số người dự kiến: <strong>{total === null ? '—' : `${total} người`}</strong>
        </p>
      </fieldset>
    </>
  )
}
