import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router'

import { bookingCode, type Booking } from '../api/bookings'
import { ApiError } from '../api/client'
import { editPost, fetchPost, type Post, type PostField, type PostFieldValues } from '../api/posts'
import { useApiData } from '../api/useApiData'
import { useAuth } from '../auth/context'
import { Dialog } from '../components/Dialog'
import { FormMessage } from '../components/Field'
import { HostJoinRequests } from '../components/HostJoinRequests'
import { ChevronRightIcon, ClockIcon, CourtIcon, InfoIcon, PencilIcon, UsersIcon } from '../components/Icons'
import { ImagePicker } from '../components/ImagePicker'
import { LoadError } from '../components/LoadError'
import { LoadingState } from '../components/LoadingState'
import { MatchCourtCard } from '../components/MatchCourtCard'
import { PostFields } from '../components/PostFields'
import { PostStatus } from '../components/PostStatus'
import { dateTimeLabel, longDateLabel, timeOf, venueDateOf } from '../lib/format'
import { fieldMessage, generalMessage } from '../lib/messages'
import { closedReason, imageUrl, isEditable, POST_FIELDS, postFieldValues, skillRangeLabel } from '../lib/posts'
import { SELF_REPORTED_NOTE } from '../lib/skills'
import { useAutoRefresh } from '../lib/useAutoRefresh'
import { useFieldFocus } from '../lib/useFieldFocus'
import { usePageTitle } from '../lib/usePageTitle'
import { addImages, normalizeLineBreaks, postFieldCodes } from '../lib/validation'
import { parsePostId, PATHS } from '../routes'
import { ForbiddenPage } from './ForbiddenPage'

/**
 * M-04 Host – manage match. F06 shows the post as FR-32 requires and lets the host edit it
 * (UC-18); F08 adds the request list and F09 the court confirmation to this screen.
 */
export function HostMatchPage() {
  const { postId } = useParams()
  const id = parsePostId(postId)
  if (id === null) return <MatchNotFound />
  return <HostMatch key={id} postId={id} />
}

function MatchNotFound() {
  usePageTitle('Không tìm thấy kèo')
  return (
    <section className="page page--narrow">
      <h1 className="page__title">Không tìm thấy kèo</h1>
      <p>Kèo này không tồn tại hoặc đường dẫn đã thay đổi.</p>
      <Link className="button button--primary" to={PATHS.myMatches}>
        Xem kèo của tôi
      </Link>
    </section>
  )
}

type Notice = 'created' | 'saved' | 'secured'

function HostMatch({ postId }: { postId: number }) {
  const { getToken, signOut, profile } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()

  const load = useCallback(
    async (signal: AbortSignal) => {
      const token = await getToken()
      if (!token) throw new ApiError(401, 'unauthorized', 'The session has ended.')
      return fetchPost(postId, token, signal)
    },
    [getToken, postId],
  )
  const data = useApiData(`post:${postId}:${profile?.id ?? ''}`, load)
  const { reload } = data
  const [editing, setEditing] = useState(false)
  // An edit is being sent: the Edit match modal stays open until its result is shown.
  const [saving, setSaving] = useState(false)
  // FR-33, BR-19: the post closes at its hold deadline or start time, by server time. Paused
  // while the Edit match modal is open: a failed reload would replace the post with an error and
  // close the form with the host's changes; the server checks the edit again anyway (UC-18 E1).
  useAutoRefresh(reload, !editing)

  // The post returned by a successful edit is shown until a newer read arrives.
  const [saved, setSaved] = useState<{ post: Post; at: number } | null>(null)
  const post = saved && saved.at > (data.loadedAt ?? 0) ? saved.post : data.data
  // The booking just created from the hold (F09), shown once with its code.
  const [secured, setSecured] = useState<Booking | null>(null)
  const [notice, setNotice] = useState<Notice | null>(() =>
    (location.state as { created?: boolean } | null)?.created ? 'created' : null,
  )
  // Only the host's own view is titled with the post; the 403 and 404 pages set their own title.
  usePageTitle(post?.is_host ? post.title : 'Quản lý kèo')

  useEffect(() => {
    // "Đã đăng kèo" is shown once: a reload or Back must not show it again.
    if (location.state) navigate(location.pathname, { replace: true, state: null })
  }, [location.state, location.pathname, navigate])

  const sessionEnded = data.error instanceof ApiError && data.error.status === 401
  useEffect(() => {
    if (sessionEnded) void signOut() // RequireAuth sends the user to log in and back here
  }, [sessionEnded, signOut])

  if (data.error instanceof ApiError && data.error.status === 404) return <MatchNotFound />
  // NFR-11: only the host manages a post; the server checks every edit again.
  if (post && !post.is_host) return <ForbiddenPage />

  return (
    <section className="page">
      <nav className="breadcrumb" aria-label="Đường dẫn">
        <ol>
          <li>
            <Link to={PATHS.myMatches}>Kèo của tôi</Link>
          </li>
          <li aria-current="page">
            <ChevronRightIcon className="breadcrumb__sep" />
            {post?.title ?? '…'}
          </li>
        </ol>
      </nav>

      {!post ? (
        data.error && !sessionEnded ? (
          <>
            <h1 className="page__title">Quản lý kèo</h1>
            <LoadError error={data.error} what="kèo" onRetry={reload} />
          </>
        ) : (
          <LoadingState label="Đang tải kèo…" />
        )
      ) : (
        <>
          <header className="match-head">
            <div className="match-head__text">
              <h1 className="page__title page__title--tight">{post.title}</h1>
              <PostStatus post={post} />
            </div>
            <div className="match-head__actions">
              <button
                type="button"
                className="button button--primary"
                disabled={!isEditable(post)}
                aria-describedby={isEditable(post) ? undefined : 'match-closed-reason'}
                onClick={() => {
                  setNotice(null)
                  setEditing(true)
                }}
              >
                <PencilIcon className="inline-icon" /> Sửa kèo
              </button>
              {!isEditable(post) && (
                <p id="match-closed-reason" className="muted match-head__reason">
                  {closedReason(post)} Không thể sửa kèo đã đóng.
                </p>
              )}
            </div>
          </header>

          {notice === 'created' && (
            <FormMessage kind="success">
              Đã đăng kèo.
              {post.hold_expires_at && ` Sân đang được giữ tạm cho kèo đến ${dateTimeLabel(post.hold_expires_at)}.`}
            </FormMessage>
          )}
          {notice === 'saved' && <FormMessage kind="success">Đã lưu thay đổi của kèo.</FormMessage>}
          {notice === 'secured' && secured && (
            <FormMessage kind="success">
              Đã đặt sân cho kèo: {bookingCode(secured.id)} · {secured.court_name},{' '}
              {longDateLabel(venueDateOf(secured.start))} · {timeOf(secured.start)}–{timeOf(secured.end)} ·{' '}
              {secured.headcount} người. <Link to={PATHS.myBookings}>Xem trong Lịch đặt của tôi</Link>
            </FormMessage>
          )}

          <div className="match-layout match-layout--detail">
            <HostJoinRequests postId={post.id} updatedAt={post.updated_at} onChanged={reload} />
            <div className="match-side">
              <MatchCourtCard
                post={post}
                onConverted={(booking) => {
                  setSecured(booking)
                  setNotice('secured')
                  reload() // FR-32: the post now shows Court Secured, by the server
                }}
                onStale={reload}
              />
              <MatchDetails post={post} />
            </div>
          </div>

          <Dialog open={editing} onClose={() => setEditing(false)} title="Sửa kèo" wide locked={saving}>
            <EditMatchForm
              post={post}
              saving={saving}
              onSavingChange={setSaving}
              onCancel={() => setEditing(false)}
              onSaved={(updated) => {
                setSaved({ post: updated, at: Date.now() })
                setEditing(false)
                setNotice('saved')
              }}
              onStale={reload}
              reloading={data.refreshing}
              onSessionEnded={() => void signOut()}
            />
          </Dialog>
        </>
      )}
    </section>
  )
}

/** FR-32: court and recruitment status, hold deadline, N and r; BR-16: no contact data. */
function MatchDetails({ post }: { post: Post }) {
  const date = venueDateOf(post.start)
  return (
    <article className="card match-details" aria-labelledby="details-title">
      <h2 id="details-title" className="visually-hidden">
        Thông tin kèo
      </h2>
      <CourtNotice post={post} />

      <ul className="fact-list">
        <li>
          <CourtIcon className="inline-icon" />
          <span>{post.court.name}</span>
        </li>
        <li>
          <ClockIcon className="inline-icon" />
          <span>
            {longDateLabel(date)} · {timeOf(post.start)}–{timeOf(post.end)}
          </span>
        </li>
        <li>
          <UsersIcon className="inline-icon" />
          <span>
            Trình độ nhận vào: {skillRangeLabel(post.skill_min, post.skill_max)}
            <span className="muted fact-list__note">{SELF_REPORTED_NOTE}</span>
          </span>
        </li>
      </ul>

      <dl className="headcount">
        <div className="headcount__item headcount__item--main">
          <dt>Còn trống</dt>
          <dd>{post.remaining}</dd>
        </div>
        <div className="headcount__item">
          <dt>Tổng dự kiến</dt>
          <dd>{post.planned_total}</dd>
        </div>
        <div className="headcount__item">
          <dt>Nhóm của bạn</dt>
          <dd>{post.host_group_headcount}</dd>
        </div>
        <div className="headcount__item">
          <dt>Cần tuyển</dt>
          <dd>{post.additional_places}</dd>
        </div>
        <div className="headcount__item">
          <dt>Đã duyệt</dt>
          <dd>{post.approved_headcount}</dd>
        </div>
      </dl>

      {post.description && (
        <section className="match-details__section" aria-labelledby="description-title">
          <h3 id="description-title" className="match-details__heading">
            Mô tả
          </h3>
          <p className="match-details__description">{post.description}</p>
        </section>
      )}

      {post.images.length > 0 && (
        <section className="match-details__section" aria-labelledby="images-title">
          <h3 id="images-title" className="match-details__heading">
            Ảnh
          </h3>
          <ul className="match-gallery">
            {post.images.map((image, index) => (
              <li key={image.id}>
                <img
                  src={imageUrl(image.path)}
                  alt={`Ảnh ${index + 1} của kèo ${post.title}`}
                  className="match-gallery__img"
                  loading="lazy"
                />
              </li>
            ))}
          </ul>
        </section>
      )}

      <p className="muted match-details__meta">
        Đăng lúc {dateTimeLabel(post.created_at)}
        {post.updated_at && ` · Sửa lần cuối ${dateTimeLabel(post.updated_at)}`}
      </p>
    </article>
  )
}

/** FR-32 / BR-08: say plainly whether the post has a court. */
function CourtNotice({ post }: { post: Post }) {
  switch (post.court_status) {
    case 'held':
      return (
        <p className="notice notice--warning">
          <InfoIcon className="inline-icon" />
          <span>
            <strong>Sân chưa được đặt.</strong> Sân chỉ được giữ tạm cho kèo đến{' '}
            <strong>{post.hold_expires_at ? dateTimeLabel(post.hold_expires_at) : '—'}</strong>. Nếu chưa xác nhận
            đặt sân trước hạn, khung giờ trở lại lịch và kèo sẽ đóng.
          </span>
        </p>
      )
    case 'court_secured':
      return (
        <p className="notice notice--success">
          <InfoIcon className="inline-icon" />
          <span>Sân đã được đặt cho kèo này.</span>
        </p>
      )
    case 'hold_expired':
      return (
        <p className="notice notice--off">
          <InfoIcon className="inline-icon" />
          <span>
            Kèo không còn sân: hạn giữ sân đã qua mà chưa xác nhận đặt sân. Những người đã được duyệt vẫn được lưu lại.
          </span>
        </p>
      )
    case 'court_canceled':
      return (
        <p className="notice notice--off">
          <InfoIcon className="inline-icon" />
          <span>Kèo không còn sân: lịch đặt sân của kèo đã bị hủy.</span>
        </p>
      )
  }
}

/** Two values as the server would store them: stripped, every line break as LF. */
function sameValue(a: string, b: string): boolean {
  return normalizeLineBreaks(a).trim() === normalizeLineBreaks(b).trim()
}

/**
 * The values that differ from the stored post: only they are sent (UC-18 step 2). Compared as
 * the server would store them, so retyping the same text is not a change.
 */
function changedFields(values: PostFieldValues, stored: PostFieldValues): Partial<PostFieldValues> {
  const changes: Partial<PostFieldValues> = {}
  for (const field of POST_FIELDS) {
    if (!sameValue(values[field], stored[field])) changes[field] = values[field]
  }
  return changes
}

/**
 * The form after the post was loaded again (a stale edit, another tab): a field the host has not
 * changed shows the new value, a changed one keeps the host's draft.
 */
function followStored(values: PostFieldValues, before: PostFieldValues, after: PostFieldValues): PostFieldValues {
  const next = { ...values }
  for (const field of POST_FIELDS) {
    if (sameValue(values[field], before[field])) next[field] = after[field]
  }
  return next
}

/**
 * UC-18 Edit match. The court, time and hold deadline are shown read-only and never sent; the
 * server rechecks everything against current data, so a stale form gets a clear answer (E1–E3).
 */
function EditMatchForm({
  post,
  saving,
  onSavingChange,
  onCancel,
  onSaved,
  onStale,
  reloading,
  onSessionEnded,
}: {
  post: Post
  /** Kept by the page, which locks the modal while an edit is sent. */
  saving: boolean
  onSavingChange: (saving: boolean) => void
  onCancel: () => void
  onSaved: (post: Post) => void
  onStale: () => void
  /** The post is being loaded again after a stale edit: saving waits for the current data. */
  reloading: boolean
  onSessionEnded: () => void
}) {
  const { getToken } = useAuth()
  const [stored, setStored] = useState(() => postFieldValues(post))
  const [values, setValues] = useState<PostFieldValues>(stored)
  // The post was loaded again: compare with, and show, its current values (adjusting state while
  // rendering, as React recommends for state that follows a prop).
  const latest = postFieldValues(post)
  if (POST_FIELDS.some((field) => latest[field] !== stored[field])) {
    setStored(latest)
    setValues(followStored(values, stored, latest))
  }
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [files, setFiles] = useState<File[]>([])
  const [removed, setRemoved] = useState<ReadonlySet<number>>(new Set())
  const [imageError, setImageError] = useState<string | undefined>()
  const [message, setMessage] = useState<string | null>(null)
  const [closed, setClosed] = useState(false)
  const fields = useFieldFocus<PostField>()

  const changes = changedFields(values, stored)
  // Only images the post still has: one removed meanwhile (another tab) is no longer sent.
  const removeIds = post.images.filter((image) => removed.has(image.id)).map((image) => image.id)
  const dirty = Object.keys(changes).length > 0 || files.length > 0 || removeIds.length > 0
  const kept = post.images.length - removeIds.length

  function change(field: PostField, value: string) {
    setValues((current) => ({ ...current, [field]: value }))
    setErrors((current) => {
      if (!(field in current)) return current
      const next = { ...current }
      delete next[field]
      return next
    })
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setMessage(null)
    const codes = postFieldCodes(values)
    if (!codes.additional_places && Number(values.additional_places) < post.approved_headcount) {
      codes.additional_places = 'below_approved' // BR-22: Approved participants stay
    }
    if (Object.keys(codes).length > 0) {
      setErrors(Object.fromEntries(Object.entries(codes).map(([f, c]) => [f, fieldMessage(f, c)])))
      const first = POST_FIELDS.find((field) => codes[field])
      if (first) fields.focus(first)
      return // UC-18 E2: nothing is sent
    }
    setErrors({})
    if (!dirty) return

    onSavingChange(true)
    try {
      const token = await getToken()
      if (!token) {
        onSessionEnded()
        return
      }
      onSaved(await editPost(token, post.id, changes, files, removeIds))
    } catch (error) {
      if (!(error instanceof ApiError)) {
        setMessage(generalMessage(error))
        return
      }
      if (error.status === 401) {
        onSessionEnded()
        return
      }
      if (error.code === 'post_not_editable' || error.status === 404) {
        setClosed(true) // UC-18 E1: the post closed meanwhile; show its current state
        onStale()
      }
      if (error.code === 'image_too_large' || error.code === 'unsupported_image_type') {
        setImageError(generalMessage(error))
      }
      if (error.code === 'invalid_input') {
        const fieldErrors: Record<string, string> = {}
        for (const field of error.fields) {
          const text = fieldMessage(field.field, field.code)
          if (field.field === 'images' || field.field === 'remove_image_ids') setImageError(text)
          else fieldErrors[field.field] = text
        }
        setErrors(fieldErrors)
        if (error.fields.some((field) => field.field === 'remove_image_ids' || field.field === 'images')) {
          // The images changed meanwhile (another tab): load them again; the choice is kept.
          onStale()
        }
        if (error.fields.some((field) => field.code === 'below_approved')) {
          // UC-18 E3: a request was approved meanwhile; load the current q and r.
          setMessage('Số người đã được duyệt vừa thay đổi. Thông tin mới nhất đã được tải lại, vui lòng kiểm tra.')
          onStale()
          return
        }
      }
      setMessage(generalMessage(error))
    } finally {
      onSavingChange(false)
    }
  }

  const disabled = saving || closed
  return (
    <form className="form" noValidate onSubmit={(event) => void handleSubmit(event)}>
      {message && <FormMessage kind="error">{message}</FormMessage>}

      <div className="readonly-box">
        <p className="readonly-box__title">Không thể thay đổi sau khi đăng</p>
        <dl className="readonly-box__list">
          <div>
            <dt>Sân</dt>
            <dd>{post.court.name}</dd>
          </div>
          <div>
            <dt>Giờ chơi</dt>
            <dd>
              {longDateLabel(venueDateOf(post.start))} · {timeOf(post.start)}–{timeOf(post.end)}
            </dd>
          </div>
          {post.hold_expires_at && (
            <div>
              <dt>Hạn giữ sân</dt>
              <dd>{dateTimeLabel(post.hold_expires_at)}</dd>
            </div>
          )}
        </dl>
      </div>

      <PostFields
        idPrefix="edit-match"
        values={values}
        errors={errors}
        onChange={change}
        register={fields.register}
        approved={post.approved_headcount}
        disabled={disabled}
      />
      <ImagePicker
        id="edit-match-images"
        stored={post.images}
        removedIds={removed}
        onToggleStored={(imageId) => {
          setRemoved((current) => {
            const next = new Set(current)
            if (!next.delete(imageId)) next.add(imageId)
            return next
          })
          setImageError(undefined)
        }}
        files={files}
        error={imageError}
        disabled={disabled}
        onAdd={(chosen) => {
          const result = addImages(files, chosen, kept)
          setFiles(result.files)
          setImageError(result.code ? fieldMessage('images', result.code) : undefined)
        }}
        onRemove={(index) => {
          setFiles((current) => current.filter((_, i) => i !== index))
          setImageError(undefined)
        }}
      />

      <div className="button-row dialog__actions">
        <button type="submit" className="button button--primary" disabled={disabled || !dirty || reloading}>
          {saving ? 'Đang lưu…' : 'Lưu thay đổi'}
        </button>
        <button type="button" className="button button--ghost" onClick={onCancel} disabled={saving}>
          Hủy
        </button>
      </div>
    </form>
  )
}
