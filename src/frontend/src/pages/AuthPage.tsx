import { useRef, useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate, useSearchParams } from 'react-router'

import { registerAccount } from '../api/accounts'
import { ApiError } from '../api/client'
import { SignInError, useAuth, type SignInFailure } from '../auth/context'
import { CheckCircleIcon } from '../components/Icons'
import { FormMessage, SelectField, TextField } from '../components/Field'
import { LoadingState } from '../components/LoadingState'
import { fieldMessage, fieldMessages, generalMessage } from '../lib/messages'
import { SELF_REPORTED_NOTE, SKILL_LEVELS, skillOptionLabel } from '../lib/skills'
import { usePageTitle } from '../lib/usePageTitle'
import {
  compact,
  displayNameCode,
  emailCode,
  passwordCode,
  phoneCode,
  skillCode,
} from '../lib/validation'
import { canOpen, homeFor, PATHS, safeNext } from '../routes'

type Mode = 'login' | 'register'
type CarriedState = { email?: string; registered?: boolean } | null

const SIGN_IN_MESSAGES: Record<SignInFailure, string> = {
  // UC-02 E1 / AC-04: one generic message, never which field is wrong.
  invalid_credentials: 'Email hoặc mật khẩu không đúng.',
  rate_limited: 'Bạn đã thử đăng nhập quá nhiều lần. Vui lòng đợi vài phút rồi thử lại.',
  network: 'Không kết nối được máy chủ. Vui lòng kiểm tra mạng và thử lại.',
  no_profile: 'Tài khoản này chưa có hồ sơ. Vui lòng liên hệ quản lý sân.',
  not_configured: 'Chức năng đăng nhập chưa được cấu hình.',
}

/** P-01 Sign up / Log in (UC-01, UC-02; FR-01-FR-03). */
export function AuthPage({ mode }: { mode: Mode }) {
  const { status, profile } = useAuth()
  const location = useLocation()
  const [params] = useSearchParams()
  const carried = location.state as CarriedState
  const [email, setEmail] = useState(carried?.email ?? '')
  usePageTitle(mode === 'login' ? 'Đăng nhập' : 'Đăng ký')

  const next = safeNext(params.get('next'))
  const search = next ? `?next=${encodeURIComponent(next)}` : ''

  if (status === 'loading') return <LoadingState label="Đang tải…" />
  if (status === 'signed_in' && profile) {
    // UC-02 step 5 / A1: back to the page that required log-in if the role may open it.
    const target = next && canOpen(next, profile.role) ? next : homeFor(profile.role)
    return <Navigate to={target} replace />
  }

  return (
    <div className="auth-page">
      {/* The page heading names the form; the hero text is the visual title of the mockup. */}
      <h1 className="visually-hidden">{mode === 'login' ? 'Đăng nhập' : 'Đăng ký'}</h1>
      <aside className="auth-hero" aria-label="Lợi ích khi có tài khoản">
        <p className="auth-hero__title">Một tài khoản để đặt sân và tham gia kèo</p>
        <ul className="auth-hero__list">
          <li>
            <CheckCircleIcon /> Đặt giờ trống và được xác nhận ngay
          </li>
          <li>
            <CheckCircleIcon /> Tạo kèo, giữ sân và duyệt người tham gia
          </li>
          <li>
            <CheckCircleIcon /> Tìm kèo hợp với trình độ của bạn
          </li>
        </ul>
      </aside>

      <div className="auth-card card">
        <nav className="tabs" aria-label="Đăng nhập hoặc đăng ký">
          <Link
            to={{ pathname: PATHS.login, search }}
            state={{ email }}
            className="tabs__tab"
            aria-current={mode === 'login' ? 'page' : undefined}
          >
            Đăng nhập
          </Link>
          <Link
            to={{ pathname: PATHS.register, search }}
            state={{ email }}
            className="tabs__tab"
            aria-current={mode === 'register' ? 'page' : undefined}
          >
            Đăng ký
          </Link>
        </nav>

        {mode === 'login' ? (
          <LoginForm
            key="login"
            email={email}
            onEmailChange={setEmail}
            justRegistered={Boolean(carried?.registered)}
            search={search}
          />
        ) : (
          <RegisterForm key="register" email={email} onEmailChange={setEmail} search={search} />
        )}
      </div>
    </div>
  )
}

type FormProps = { email: string; onEmailChange: (value: string) => void; search: string }

function LoginForm({ email, onEmailChange, justRegistered, search }: FormProps & { justRegistered: boolean }) {
  const { signIn } = useAuth()
  const [password, setPassword] = useState('')
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const emailRef = useRef<HTMLInputElement>(null)
  const passwordRef = useRef<HTMLInputElement>(null)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)
    const missing: Record<string, string> = {}
    if (!email.trim()) missing.email = fieldMessage('email', 'required')
    if (!password) missing.password = fieldMessage('password', 'required')
    setErrors(missing)
    if (missing.email) return emailRef.current?.focus()
    if (missing.password) return passwordRef.current?.focus()

    setSubmitting(true)
    try {
      await signIn(email, password) // AuthPage redirects once the session is ready
    } catch (error) {
      const reason = error instanceof SignInError ? error.reason : 'network'
      setFormError(SIGN_IN_MESSAGES[reason])
      setPassword('')
      passwordRef.current?.focus()
      setSubmitting(false)
    }
  }

  return (
    <form className="form" noValidate onSubmit={(event) => void handleSubmit(event)}>
      {justRegistered && !formError && (
        <FormMessage kind="success">Đăng ký thành công. Hãy đăng nhập để tiếp tục.</FormMessage>
      )}
      {formError && <FormMessage kind="error">{formError}</FormMessage>}

      <TextField
        ref={emailRef}
        id="login-email"
        label="Email"
        type="email"
        autoComplete="email"
        inputMode="email"
        required
        value={email}
        error={errors.email}
        onChange={(event) => onEmailChange(event.target.value)}
      />
      <TextField
        ref={passwordRef}
        id="login-password"
        label="Mật khẩu"
        type="password"
        autoComplete="current-password"
        required
        value={password}
        error={errors.password}
        onChange={(event) => setPassword(event.target.value)}
      />

      <button type="submit" className="button button--primary button--block" disabled={submitting}>
        {submitting ? 'Đang đăng nhập…' : 'Đăng nhập'}
      </button>
      <p className="form__note">
        Chưa có tài khoản?{' '}
        <Link to={{ pathname: PATHS.register, search }} state={{ email }}>
          Đăng ký
        </Link>
      </p>
    </form>
  )
}

type RegisterValues = { display_name: string; phone: string; password: string; skill_level: number | null }
const FIELD_ORDER = ['display_name', 'email', 'phone', 'password', 'skill_level'] as const

function RegisterForm({ email, onEmailChange, search }: FormProps) {
  const navigate = useNavigate()
  const [values, setValues] = useState<RegisterValues>({
    display_name: '',
    phone: '',
    password: '',
    skill_level: null, // no default: choosing a level is required (FR-02, AC-02f)
  })
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const nameRef = useRef<HTMLInputElement>(null)
  const emailRef = useRef<HTMLInputElement>(null)
  const phoneRef = useRef<HTMLInputElement>(null)
  const passwordRef = useRef<HTMLInputElement>(null)
  const skillRef = useRef<HTMLSelectElement>(null)

  function set<K extends keyof RegisterValues>(key: K, value: RegisterValues[K]) {
    setValues((current) => ({ ...current, [key]: value }))
  }

  function showErrors(messages: Record<string, string>) {
    setErrors(messages)
    setValues((current) => ({ ...current, password: '' })) // UC-01 E1: keep all but the password
    const byField = {
      display_name: nameRef,
      email: emailRef,
      phone: phoneRef,
      password: passwordRef,
      skill_level: skillRef,
    }
    const first = FIELD_ORDER.find((field) => messages[field])
    if (first) byField[first].current?.focus() // move focus to the first field with an error
  }

  function checkEmailOnBlur() {
    // PA3 6.2.1: the e-mail is validated when the field loses focus and on submit.
    if (!email.trim()) return
    const code = emailCode(email)
    setErrors((current) => {
      const updated = { ...current }
      if (code) updated.email = fieldMessage('email', code)
      else delete updated.email
      return updated
    })
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)
    const codes = compact({
      display_name: displayNameCode(values.display_name),
      email: emailCode(email),
      phone: phoneCode(values.phone),
      password: passwordCode(values.password),
      skill_level: skillCode(values.skill_level),
    })
    if (Object.keys(codes).length > 0) {
      showErrors(Object.fromEntries(Object.entries(codes).map(([f, c]) => [f, fieldMessage(f, c)])))
      return
    }

    setSubmitting(true)
    try {
      await registerAccount({
        email: email.trim(),
        password: values.password,
        display_name: values.display_name.trim(),
        phone: values.phone.trim(),
        skill_level: values.skill_level,
      })
      // UC-01 step 6: report success and continue with the log-in form, e-mail kept.
      navigate({ pathname: PATHS.login, search }, { state: { email: email.trim(), registered: true } })
    } catch (error) {
      setSubmitting(false)
      const onForm =
        error instanceof ApiError && error.code === 'invalid_input'
          ? error.fields.filter((f) => (FIELD_ORDER as readonly string[]).includes(f.field))
          : []
      if (onForm.length > 0) {
        showErrors(fieldMessages(onForm))
      } else {
        // Also covers an error on a field that is not on this form: never fail silently.
        setFormError(generalMessage(error)) // UC-01 E2: no account was created
        setValues((current) => ({ ...current, password: '' }))
      }
    }
  }

  return (
    <form className="form" noValidate onSubmit={(event) => void handleSubmit(event)}>
      {formError && <FormMessage kind="error">{formError}</FormMessage>}

      <TextField
        ref={nameRef}
        id="display_name"
        label="Họ và tên"
        autoComplete="name"
        required
        value={values.display_name}
        error={errors.display_name}
        hint="Tên hiển thị cho người chơi khác, 1–50 ký tự"
        onChange={(event) => set('display_name', event.target.value)}
      />
      <TextField
        ref={emailRef}
        id="email"
        label="Email"
        type="email"
        autoComplete="email"
        inputMode="email"
        required
        value={email}
        error={errors.email}
        hint="Dùng để đăng nhập"
        onChange={(event) => onEmailChange(event.target.value)}
        onBlur={checkEmailOnBlur}
      />
      <TextField
        ref={phoneRef}
        id="phone"
        label="Số điện thoại"
        type="tel"
        autoComplete="tel"
        inputMode="tel"
        required
        value={values.phone}
        error={errors.phone}
        hint="Dùng để liên hệ về lịch đặt sân. Chủ kèo và bạn chỉ thấy số của nhau sau khi yêu cầu tham gia được duyệt."
        onChange={(event) => set('phone', event.target.value)}
      />
      <TextField
        ref={passwordRef}
        id="password"
        label="Mật khẩu"
        type="password"
        autoComplete="new-password"
        required
        value={values.password}
        error={errors.password}
        hint="Ít nhất 8 ký tự, có cả chữ và số"
        onChange={(event) => set('password', event.target.value)}
      />
      <SelectField
        ref={skillRef}
        id="skill_level"
        label="Trình độ"
        required
        value={values.skill_level ?? ''}
        error={errors.skill_level}
        hint={`${SELF_REPORTED_NOTE} · đổi được trong Hồ sơ`}
        onChange={(event) => set('skill_level', event.target.value ? Number(event.target.value) : null)}
      >
        <option value="">Chọn trình độ</option>
        {SKILL_LEVELS.map((level) => (
          <option key={level.value} value={level.value}>
            {skillOptionLabel(level.value)}
          </option>
        ))}
      </SelectField>

      <button type="submit" className="button button--primary button--block" disabled={submitting}>
        {submitting ? 'Đang tạo tài khoản…' : 'Tạo tài khoản'}
      </button>
      <p className="form__note">
        Đăng ký xong, bạn chuyển sang đăng nhập; đăng nhập xong sẽ quay lại trang bạn đang xem. Đã có
        tài khoản?{' '}
        <Link to={{ pathname: PATHS.login, search }} state={{ email }}>
          Đăng nhập
        </Link>
      </p>
    </form>
  )
}
