import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router'

import { ApiError } from '../api/client'
import { fetchCourt } from '../api/courts'
import { createPost, fetchHoldPreview, type PostField, type PostFieldValues } from '../api/posts'
import { useApiData } from '../api/useApiData'
import { useAuth } from '../auth/context'
import { FormMessage } from '../components/Field'
import { ChevronRightIcon, ClockIcon, CourtIcon, InfoIcon, TagIcon, UsersIcon } from '../components/Icons'
import { ImagePicker } from '../components/ImagePicker'
import { LoadError } from '../components/LoadError'
import { LoadingState } from '../components/LoadingState'
import { PostFields } from '../components/PostFields'
import { dateTimeLabel, formatVnd, longDateLabel, timeOf, venueDateOf } from '../lib/format'
import { fieldMessage, generalMessage } from '../lib/messages'
import { CANCELLATION_HOURS, HOLD_HOURS } from '../lib/policy'
import { EMPTY_POST_FIELDS, POST_FIELDS } from '../lib/posts'
import { useAutoRefresh } from '../lib/useAutoRefresh'
import { useFieldFocus } from '../lib/useFieldFocus'
import { usePageTitle } from '../lib/usePageTitle'
import { addImages, postFieldCodes } from '../lib/validation'
import { courtSelectionUrl, courtUrl, myMatchUrl, PATHS, readInterval, type SelectedInterval } from '../routes'

/** Fields of the interval chosen on G-02; the server reports them when it cannot hold it. */
const INTERVAL_FIELDS = ['court_id', 'start', 'end']

/** The Vietnamese reasons of an error about the interval itself (UC-08 E2, UC-14). */
function intervalReasons(error: unknown): string[] | null {
  if (!(error instanceof ApiError)) return null
  if (error.code === 'interval_taken') return [generalMessage(error)]
  if (error.status !== 422) return null
  const reasons = error.fields
    .filter((field) => INTERVAL_FIELDS.includes(field.field))
    .map((field) => fieldMessage(field.field, field.code))
  return reasons.length > 0 ? reasons : null
}

/**
 * M-03 Create a match (UC-08; FR-30–FR-34). Opened from G-02 with the chosen interval in the URL
 * (newMatchUrl); the URL is never trusted: the server checks the interval again (UC-14).
 */
export function NewMatchPage() {
  const [params] = useSearchParams()
  const interval = readInterval(params)
  usePageTitle('Tạo kèo')
  if (!interval) return <NoInterval />
  return <NewMatch key={`${interval.courtId}:${interval.start}:${interval.end}`} interval={interval} />
}

function NoInterval() {
  return (
    <section className="page page--narrow">
      <h1 className="page__title">Tạo kèo</h1>
      <p>Chưa có khung giờ nào được chọn. Hãy chọn sân và các khung giờ trống liền nhau, rồi bấm “Tạo kèo”.</p>
      <Link className="button button--primary" to={PATHS.home}>
        Chọn sân và khung giờ
      </Link>
    </section>
  )
}

function NewMatch({ interval }: { interval: SelectedInterval }) {
  const { getToken, signOut } = useAuth()
  const navigate = useNavigate()

  const loadCourt = useCallback((signal: AbortSignal) => fetchCourt(interval.courtId, signal), [interval.courtId])
  const court = useApiData(`court:${interval.courtId}`, loadCourt)
  const loadPreview = useCallback(
    async (signal: AbortSignal) => {
      const token = await getToken()
      if (!token) throw new ApiError(401, 'unauthorized', 'The session has ended.')
      return fetchHoldPreview(token, interval, signal)
    },
    [getToken, interval],
  )
  const preview = useApiData(`hold-preview:${interval.courtId}:${interval.start}:${interval.end}`, loadPreview)
  // The deadline min(now + 48 h, start − 6 h) and the hold count follow server time.
  useAutoRefresh(preview.reload)

  const [values, setValues] = useState<PostFieldValues>(EMPTY_POST_FIELDS)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [files, setFiles] = useState<File[]>([])
  const [imageError, setImageError] = useState<string | undefined>()
  const [message, setMessage] = useState<string | null>(null)
  const [taken, setTaken] = useState<string[] | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const fields = useFieldFocus<PostField>()

  const sessionEnded = preview.error instanceof ApiError && preview.error.status === 401
  useEffect(() => {
    // The session ended while the page was open: RequireAuth sends the user to log in and back.
    if (sessionEnded) void signOut()
  }, [sessionEnded, signOut])

  const date = venueDateOf(interval.start)
  const changeUrl = courtSelectionUrl(interval)
  const reasons = taken ?? intervalReasons(preview.error)
  const limitReached = preview.data !== null && preview.data.valid_holds >= preview.data.hold_limit

  function change(field: PostField, value: string) {
    setValues((current) => ({ ...current, [field]: value }))
    setErrors((current) => {
      if (!(field in current)) return current
      const next = { ...current }
      delete next[field] // the field is being corrected
      return next
    })
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setMessage(null)
    const codes = postFieldCodes(values)
    if (Object.keys(codes).length > 0) {
      setErrors(Object.fromEntries(Object.entries(codes).map(([f, c]) => [f, fieldMessage(f, c)])))
      const first = POST_FIELDS.find((field) => codes[field])
      if (first) fields.focus(first)
      return // AC-27: nothing is sent
    }
    setErrors({})

    setSubmitting(true)
    try {
      const token = await getToken()
      if (!token) {
        await signOut()
        return
      }
      const post = await createPost(token, interval, values, files)
      // UC-08 step 6: show the published post with its hold deadline.
      navigate(myMatchUrl(post.id), { replace: true, state: { created: true } })
    } catch (error) {
      if (!(error instanceof ApiError)) {
        setMessage(generalMessage(error))
        return
      }
      if (error.status === 401) {
        await signOut()
        return
      }
      const lost = intervalReasons(error)
      if (lost) {
        setTaken(lost) // UC-08 E2: the interval cannot be held any more; choose another one
        return
      }
      if (error.code === 'hold_limit_reached') preview.reload() // shows the limit next to the form
      if (error.code === 'image_too_large' || error.code === 'unsupported_image_type') {
        setImageError(generalMessage(error))
      }
      if (error.code === 'invalid_input') {
        const fieldErrors: Record<string, string> = {}
        for (const field of error.fields) {
          if (field.field === 'images') setImageError(fieldMessage(field.field, field.code))
          else fieldErrors[field.field] = fieldMessage(field.field, field.code)
        }
        setErrors(fieldErrors)
      }
      setMessage(generalMessage(error))
    } finally {
      setSubmitting(false)
    }
  }

  const courtName = court.data?.name ?? `Sân #${interval.courtId}`

  return (
    <section className="page">
      <nav className="breadcrumb" aria-label="Đường dẫn">
        <ol>
          <li>
            <Link to={PATHS.home}>Sân</Link>
          </li>
          <li>
            <ChevronRightIcon className="breadcrumb__sep" />
            <Link to={changeUrl}>{courtName}</Link>
          </li>
          <li aria-current="page">
            <ChevronRightIcon className="breadcrumb__sep" />
            Tạo kèo
          </li>
        </ol>
      </nav>
      <h1 className="page__title page__title--tight">Tạo kèo</h1>
      <p className="page__lead muted">
        Đăng kèo để tìm thêm người chơi. Sân được giữ tạm cho kèo đến hạn giữ; khi đủ người, bạn xác nhận đặt sân.
      </p>

      <div className="match-layout">
        <aside className="card match-summary" aria-labelledby="interval-title">
          <h2 id="interval-title" className="card__title">
            Khung giờ đã chọn
          </h2>
          <ul className="fact-list">
            <li>
              <CourtIcon className="inline-icon" />
              <span>{courtName}</span>
            </li>
            <li>
              <ClockIcon className="inline-icon" />
              <span>
                {longDateLabel(date)} · {timeOf(interval.start)}–{timeOf(interval.end)}
              </span>
            </li>
            {preview.data && (
              <li>
                <TagIcon className="inline-icon" />
                <span>
                  Tiền sân dự kiến {formatVnd(preview.data.total_price)}
                  <span className="muted fact-list__note">
                    Theo bảng giá hiện tại; giá được tính lại khi xác nhận đặt sân.
                  </span>
                </span>
              </li>
            )}
          </ul>

          {preview.loading ? (
            <LoadingState label="Đang kiểm tra khung giờ…" />
          ) : preview.data && !reasons ? (
            <div className="hold-box">
              <p className="hold-box__title">Giữ sân tạm đến {dateTimeLabel(preview.data.expires_at)}</p>
              <p className="muted">
                Hạn giữ là thời điểm sớm hơn giữa {HOLD_HOURS} giờ sau khi đăng và {CANCELLATION_HOURS} giờ trước giờ chơi, tính theo giờ máy chủ
                lúc bạn đăng. Nếu chưa xác nhận đặt sân trước hạn, khung giờ trở lại lịch và kèo sẽ đóng.
              </p>
              <p className="hold-box__count">
                <UsersIcon className="inline-icon" /> Bạn đang giữ {preview.data.valid_holds}/{preview.data.hold_limit}{' '}
                sân cho kèo
              </p>
            </div>
          ) : preview.error && !reasons && !sessionEnded ? (
            <LoadError error={preview.error} what="hạn giữ sân" onRetry={preview.reload} />
          ) : null}

          <Link className="button button--ghost button--block" to={changeUrl}>
            Đổi khung giờ
          </Link>
        </aside>

        <div className="card match-form">
          {reasons ? (
            <div className="match-blocked" role="alert">
              <h2 className="card__title">Không thể giữ khung giờ này</h2>
              <ul className="match-blocked__reasons">
                {reasons.map((reason) => (
                  <li key={reason}>{reason}</li>
                ))}
              </ul>
              <p className="muted">Chưa có kèo hay giữ sân nào được tạo. Hãy chọn khung giờ khác.</p>
              <div className="button-row">
                <Link className="button button--primary" to={courtUrl(interval.courtId, date)}>
                  Chọn khung giờ khác
                </Link>
                <Link className="button button--ghost" to={PATHS.home}>
                  Xem sân khác
                </Link>
              </div>
            </div>
          ) : (
            <form className="form" noValidate onSubmit={(event) => void handleSubmit(event)}>
              <h2 className="card__title">Thông tin kèo</h2>
              {limitReached && preview.data && (
                <p className="notice notice--warning" role="alert">
                  <InfoIcon className="inline-icon" />
                  <span>
                    Bạn đang giữ tạm {preview.data.valid_holds}/{preview.data.hold_limit} sân cho các kèo khác, nên chưa
                    thể giữ thêm sân. Hãy chờ một kèo được đặt sân hoặc hết hạn giữ.{' '}
                    <Link to={PATHS.myMatches}>Xem kèo của tôi</Link>
                  </span>
                </p>
              )}
              {message && <FormMessage kind="error">{message}</FormMessage>}

              <PostFields
                idPrefix="new-match"
                values={values}
                errors={errors}
                onChange={change}
                register={fields.register}
                disabled={submitting}
              />
              <ImagePicker
                id="new-match-images"
                files={files}
                error={imageError}
                disabled={submitting}
                onAdd={(chosen) => {
                  const result = addImages(files, chosen, 0)
                  setFiles(result.files)
                  setImageError(result.code ? fieldMessage('images', result.code) : undefined)
                }}
                onRemove={(index) => {
                  setFiles((current) => current.filter((_, i) => i !== index))
                  setImageError(undefined)
                }}
              />

              <div className="button-row form__actions">
                <button
                  type="submit"
                  className="button button--primary"
                  disabled={submitting || !preview.data || limitReached}
                >
                  {submitting ? 'Đang đăng…' : 'Đăng kèo và giữ sân'}
                </button>
                <Link className="button button--ghost" to={changeUrl}>
                  Hủy
                </Link>
              </div>
            </form>
          )}
        </div>
      </div>
    </section>
  )
}
