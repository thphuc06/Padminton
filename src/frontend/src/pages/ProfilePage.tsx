import { useRef, useState, type FormEvent } from 'react'

import { updateOwnProfile, type ProfileChanges } from '../api/accounts'
import { ApiError } from '../api/client'
import { useAuth } from '../auth/context'
import { FormMessage, SelectField, TextField } from '../components/Field'
import { initials, monthYear } from '../lib/format'
import { fieldMessage, fieldMessages, generalMessage } from '../lib/messages'
import { SELF_REPORTED_NOTE, SKILL_LEVELS, skillOptionLabel } from '../lib/skills'
import { usePageTitle } from '../lib/usePageTitle'
import { compact, phoneCode, skillCode } from '../lib/validation'

/**
 * P-02 Profile (UC-13; FR-06, AC-51, AC-52). Only the contact phone and the self-reported skill
 * level can change; the name and the e-mail are shown read-only. A new skill level applies only
 * to join requests sent afterwards (FR-06).
 */
export function ProfilePage() {
  const { profile, getToken, setProfile, signOut } = useAuth()
  const [phone, setPhone] = useState(profile?.phone ?? '')
  const [skill, setSkill] = useState<number | null>(profile?.skill_level ?? null)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [message, setMessage] = useState<{ kind: 'error' | 'success'; text: string } | null>(null)
  const [saving, setSaving] = useState(false)
  const phoneRef = useRef<HTMLInputElement>(null)
  const skillRef = useRef<HTMLSelectElement>(null)
  usePageTitle('Hồ sơ')

  if (!profile) return null // RequireAuth renders this page only with a profile

  const changes: ProfileChanges = {}
  if (phone.trim() !== (profile.phone ?? '')) changes.phone = phone.trim()
  if (skill !== profile.skill_level && skill !== null) changes.skill_level = skill
  const dirty = Object.keys(changes).length > 0 || (skill === null && profile.skill_level !== null)

  function reset() {
    setPhone(profile?.phone ?? '')
    setSkill(profile?.skill_level ?? null)
    setErrors({})
    setMessage(null)
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setMessage(null)
    const codes = compact({ phone: phoneCode(phone), skill_level: skillCode(skill) })
    if (Object.keys(codes).length > 0) {
      setErrors(Object.fromEntries(Object.entries(codes).map(([f, c]) => [f, fieldMessage(f, c)])))
      ;(codes.phone ? phoneRef : skillRef).current?.focus()
      return // AC-52: nothing is sent, the saved values stay unchanged
    }
    setErrors({})
    if (Object.keys(changes).length === 0) return

    setSaving(true)
    try {
      const token = await getToken()
      if (!token) {
        await signOut() // the session ended: RequireAuth sends the user to log in
        return
      }
      const updated = await updateOwnProfile(token, changes)
      setProfile(updated)
      setPhone(updated.phone ?? '')
      setSkill(updated.skill_level)
      setMessage({ kind: 'success', text: 'Đã lưu hồ sơ.' })
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        await signOut()
        return
      }
      if (error instanceof ApiError && error.code === 'invalid_input') {
        setErrors(fieldMessages(error.fields))
      }
      setMessage({ kind: 'error', text: generalMessage(error) })
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="page">
      <h1 className="page__title">Hồ sơ</h1>

      <div className="profile-grid">
        <div className="card">
          <div className="profile-head">
            <span className="avatar avatar--large" aria-hidden="true">
              {initials(profile.display_name)}
            </span>
            <div>
              <p className="profile-head__name">{profile.display_name}</p>
              <p className="muted">Tham gia từ {monthYear(profile.created_at)}</p>
            </div>
          </div>

          <form className="form" noValidate onSubmit={(event) => void handleSubmit(event)}>
            {message && <FormMessage kind={message.kind}>{message.text}</FormMessage>}

            <TextField
              id="profile-name"
              label="Họ và tên"
              value={profile.display_name}
              readOnly
              hint="Liên hệ quản lý sân để đổi họ tên"
            />
            <TextField
              id="profile-email"
              label="Email"
              type="email"
              value={profile.email}
              readOnly
              hint="Liên hệ quản lý sân để đổi email"
            />
            <TextField
              ref={phoneRef}
              id="profile-phone"
              label="Số điện thoại"
              type="tel"
              autoComplete="tel"
              inputMode="tel"
              required
              value={phone}
              error={errors.phone}
              hint="Dùng để liên hệ về lịch đặt sân. Chủ kèo và bạn chỉ thấy số của nhau sau khi yêu cầu tham gia được duyệt."
              onChange={(event) => setPhone(event.target.value)}
            />
            <SelectField
              ref={skillRef}
              id="profile-skill"
              label="Trình độ"
              required
              value={skill ?? ''}
              error={errors.skill_level}
              hint={`${SELF_REPORTED_NOTE} · mức mới chỉ áp dụng cho yêu cầu tham gia gửi sau khi lưu`}
              onChange={(event) => setSkill(event.target.value ? Number(event.target.value) : null)}
            >
              <option value="">Chọn trình độ</option>
              {SKILL_LEVELS.map((level) => (
                <option key={level.value} value={level.value}>
                  {skillOptionLabel(level.value)}
                </option>
              ))}
            </SelectField>

            <div className="button-row">
              <button type="submit" className="button button--primary" disabled={saving || !dirty}>
                {saving ? 'Đang lưu…' : 'Lưu thay đổi'}
              </button>
              <button type="button" className="button button--ghost" onClick={reset} disabled={saving}>
                Hủy
              </button>
            </div>
          </form>
        </div>

        <aside className="card" aria-labelledby="skill-scale-title">
          <h2 id="skill-scale-title" className="card__title">
            Các mức trình độ
          </h2>
          <p className="muted">{SELF_REPORTED_NOTE}. Chủ kèo dùng mức này để chọn người tham gia.</p>
          <ol className="skill-scale">
            {SKILL_LEVELS.map((level) => (
              <li key={level.value} className="skill-scale__item">
                <span className="badge">Mức {level.value}</span>
                <span>
                  <strong>{level.label}</strong>
                  <span className="muted skill-scale__desc">{level.description}</span>
                </span>
              </li>
            ))}
          </ol>
        </aside>
      </div>
    </section>
  )
}
