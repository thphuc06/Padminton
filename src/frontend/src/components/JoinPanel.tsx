import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'

import { ApiError } from '../api/client'
import { fetchMyRequests, submitJoinRequest, type JoinRequest } from '../api/joinRequests'
import type { Post } from '../api/posts'
import { useApiData } from '../api/useApiData'
import { useAuth } from '../auth/context'
import { fieldMessage, generalMessage } from '../lib/messages'
import { closedReason } from '../lib/posts'
import { SKILL_LEVELS } from '../lib/skills'
import { useAutoRefresh } from '../lib/useAutoRefresh'
import { JOIN_MESSAGE_MAX, joinMessageLength } from '../lib/validation'
import { loginUrl, matchUrl, myMatchUrl, PATHS } from '../routes'
import { FormMessage, SelectField, TextAreaField, TextField } from './Field'
import { RequestContact, RequestStatus } from './JoinRequestStatus'
import { LoadError } from './LoadError'
import { LoadingState } from './LoadingState'

export function JoinPanel({ post, onPostChange }: { post: Post; onPostChange: () => void }) {
  const { profile, status } = useAuth()
  if (post.is_host && profile?.role === 'player') {
    return (
      <section className="card" aria-labelledby="join-title">
        <h2 id="join-title" className="card__title">Đây là kèo của bạn</h2>
        <Link className="button button--primary button--block" to={myMatchUrl(post.id)}>Quản lý kèo</Link>
      </section>
    )
  }
  if (profile?.role === 'player') {
    return <PlayerJoinPanel key={profile.id + ':' + post.id} post={post} onPostChange={onPostChange} />
  }
  if (post.recruitment_status !== 'recruiting') return <UnavailablePanel post={post} />
  return (
    <section className="card" aria-labelledby="join-title">
      <h2 id="join-title" className="card__title">Xin vào kèo</h2>
      {status === 'loading' ? <p className="muted">Đang kiểm tra phiên đăng nhập…</p> : profile ? (
        <p className="muted">Tài khoản người chơi mới có thể gửi yêu cầu tham gia.</p>
      ) : <Link className="button button--primary button--block" to={loginUrl(matchUrl(post.id))}>Đăng nhập để xin vào kèo</Link>}
    </section>
  )
}

function UnavailablePanel({ post }: { post: Post }) {
  return (
    <section className="card" aria-labelledby="join-title">
      <h2 id="join-title" className="card__title">{post.recruitment_status === 'full' ? 'Kèo đã đủ người' : 'Kèo đã đóng'}</h2>
      <p className="muted">{post.recruitment_status === 'full' ? 'Kèo không nhận thêm yêu cầu tham gia.' : closedReason(post)}</p>
    </section>
  )
}

function PlayerJoinPanel({ post, onPostChange }: { post: Post; onPostChange: () => void }) {
  const { getToken, signOut } = useAuth()
  const current = useApiData(String(post.id), async (signal) => {
    const token = await getToken()
    if (!token) throw new ApiError(401, 'unauthorized', 'The session has ended.')
    return fetchMyRequests(token, signal, post.id)
  })
  useAutoRefresh(current.reload)
  const sessionEnded = current.error instanceof ApiError && current.error.status === 401
  useEffect(() => {
    if (sessionEnded) void signOut()
  }, [sessionEnded, signOut])

  if (current.loading || sessionEnded) return <LoadingState label="Đang kiểm tra yêu cầu tham gia…" />
  if (!current.data || current.loadedAt === null) {
    return <LoadError error={current.error} what="yêu cầu tham gia" onRetry={current.reload} />
  }
  const existing = current.data.requests[0]
  if (!existing && post.recruitment_status !== 'recruiting') return <UnavailablePanel post={post} />
  const mayApply = post.recruitment_status === 'recruiting' && (!existing || existing.status === 'invalid')

  return (
    <section className="card join-panel" aria-labelledby="join-title">
      <h2 id="join-title" className="card__title">{mayApply ? 'Xin vào kèo' : 'Yêu cầu của bạn'}</h2>
      {existing && <PreviousRequest request={existing} serverTime={current.data.server_time} loadedAt={current.loadedAt} />}
      {mayApply && <JoinForm post={post} reload={() => { current.reload(); onPostChange() }} />}
    </section>
  )
}

function PreviousRequest({ request, serverTime, loadedAt }: {
  request: JoinRequest; serverTime: string; loadedAt: number
}) {
  const isApproved = request.status === 'approved'
  const lostCourt = request.post.court_status === 'hold_expired' || request.post.court_status === 'court_canceled'
  return (
    <div className="join-panel__previous">
      <div className="join-panel__previous-status">
        <RequestStatus status={request.status} />
        <span>{request.group_size} người</span>
      </div>
      {isApproved && <RequestContact request={request} serverTime={serverTime} loadedAt={loadedAt} label="Liên hệ chủ kèo" />}
      {isApproved && lostCourt && <p className="join-warning">Yêu cầu đã được duyệt. Kèo hiện không có sân.</p>}
      {request.status === 'rejected' && <p className="muted">Bạn không thể gửi lại yêu cầu cho kèo này sau khi bị từ chối.</p>}
      <Link className="link-button" to={PATHS.myMatches + '?tab=requests'}>Xem yêu cầu đã gửi</Link>
    </div>
  )
}

function JoinForm({ post, reload }: { post: Post; reload: () => void }) {
  const { getToken, signOut } = useAuth()
  const navigate = useNavigate()
  const [size, setSize] = useState('1')
  const [low, setLow] = useState('')
  const [high, setHigh] = useState('')
  const [message, setMessage] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [fields, setFields] = useState<Record<string, string>>({})
  const busy = useRef(false)
  const count = Number(size)
  const solo = count === 1
  const validCount = Number.isInteger(count) && count >= 1 && count <= post.remaining
  const messageLength = joinMessageLength(message)

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (busy.current) return
    setError('')
    if (!validCount) {
      setFields({ group_size: 'Số người phải là số nguyên từ 1 đến ' + post.remaining + '.' })
      return
    }
    if (!solo && (Boolean(low) !== Boolean(high) || (low && Number(low) > Number(high)))) {
      setFields({ group_skill_min: 'Chọn đủ hai mức theo thứ tự, hoặc để trống cả hai.' })
      return
    }
    if (messageLength > JOIN_MESSAGE_MAX) {
      // AC-38: a longer message is refused with a message-length error, and nothing is sent.
      setFields({ message: fieldMessage('message', 'join_message_too_long') })
      return
    }
    setFields({})
    busy.current = true
    setPending(true)
    try {
      const token = await getToken()
      if (!token) throw new ApiError(401, 'unauthorized', 'The session has ended.')
      await submitJoinRequest(post.id, {
        group_size: count,
        group_skill_min: low ? Number(low) : null,
        group_skill_max: solo ? (low ? Number(low) : null) : (high ? Number(high) : null),
        message: message || null,
      }, token)
      navigate(PATHS.myMatches + '?tab=requests')
    } catch (failure) {
      if (failure instanceof ApiError && failure.status === 401) {
        void signOut()
        return
      }
      if (failure instanceof ApiError && failure.fields.length) {
        setFields(Object.fromEntries(failure.fields.map((issue) => [issue.field, fieldMessage(issue.field, issue.code)])))
        if (failure.fields.some((issue) => issue.code === 'invalid_group_size')) reload()
      } else {
        setError(generalMessage(failure))
        if (failure instanceof ApiError && failure.status === 409) reload()
      }
    } finally {
      setPending(false)
      busy.current = false
    }
  }

  const skillOptions = <>
    <option value="">Theo hồ sơ</option>
    {SKILL_LEVELS.map((level) => <option key={level.value} value={level.value}>Mức {level.value} – {level.label}</option>)}
  </>
  return (
    <form className="join-form" onSubmit={submit} noValidate>
      <p className="muted">Một yêu cầu cho cả nhóm. Chủ kèo duyệt hoặc từ chối cả nhóm.</p>
      <TextField id="join-size" label="Số người trong nhóm, tính cả bạn" type="number" min={1}
        max={post.remaining} step={1} value={size} required disabled={pending} error={fields.group_size}
        hint={'Còn ' + post.remaining + ' chỗ'}
        onChange={(event) => {
          if ((Number(event.target.value) === 1) !== solo) { setLow(''); setHigh('') }
          setSize(event.target.value)
          setFields({})
        }} />
      <div className={solo ? undefined : 'join-form__skills'}>
        <SelectField id="join-skill-min" label={solo ? 'Trình độ (không bắt buộc)' : 'Trình độ thấp nhất (không bắt buộc)'}
          value={low} onChange={(event) => setLow(event.target.value)} disabled={pending}
          error={fields.group_skill_min}>
          {skillOptions}
        </SelectField>
        {!solo && <SelectField id="join-skill-max" label="Trình độ cao nhất (không bắt buộc)"
          value={high} onChange={(event) => setHigh(event.target.value)} disabled={pending}
          error={fields.group_skill_max}>
          {skillOptions}
        </SelectField>}
      </div>
      <TextAreaField id="join-message" label="Lời nhắn cho chủ kèo (không bắt buộc)" rows={2}
        value={message} disabled={pending} error={fields.message}
        hint={`${messageLength}/${JOIN_MESSAGE_MAX} ký tự`}
        onChange={(event) => {
          setMessage(event.target.value)
          if (fields.message) {
            setFields((current) => {
              const next = { ...current }
              delete next.message
              return next
            })
          }
        }} />
      {error && <FormMessage kind="error">{error}</FormMessage>}
      <button type="submit" className="button button--primary button--block" disabled={pending}>
        {pending ? 'Đang gửi…' : 'Gửi yêu cầu'}
      </button>
      <p className="field__hint">Sau khi duyệt, bạn và chủ kèo thấy số điện thoại trong hồ sơ của nhau đến giờ chơi. Chủ kèo xác nhận sân ở bước riêng.</p>
    </form>
  )
}
