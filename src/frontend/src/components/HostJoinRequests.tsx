import { useEffect, useRef, useState } from 'react'

import { ApiError } from '../api/client'
import { decideJoinRequest, fetchHostRequests, type JoinDecision, type JoinRequest } from '../api/joinRequests'
import { useApiData } from '../api/useApiData'
import { useAuth } from '../auth/context'
import { generalMessage } from '../lib/messages'
import { skillRangeLabel } from '../lib/posts'
import { useAutoRefresh } from '../lib/useAutoRefresh'
import { FormMessage } from './Field'
import { RequestContact, RequestStatus } from './JoinRequestStatus'
import { LoadError } from './LoadError'
import { LoadingState } from './LoadingState'

export function HostJoinRequests({ postId, updatedAt, onChanged }: {
  postId: number; updatedAt: string | null; onChanged: () => void
}) {
  const { getToken, signOut, profile } = useAuth()
  const list = useApiData([profile?.id, postId, updatedAt].join(':'), async (signal) => {
    const token = await getToken()
    if (!token) throw new ApiError(401, 'unauthorized', 'The session has ended.')
    return fetchHostRequests(postId, token, signal)
  })
  const [pending, setPending] = useState<number | null>(null)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const busy = useRef(false)
  useAutoRefresh(list.reload, pending === null)
  const sessionEnded = list.error instanceof ApiError && list.error.status === 401
  useEffect(() => {
    if (sessionEnded) void signOut()
  }, [sessionEnded, signOut])

  async function decide(request: JoinRequest, decision: JoinDecision) {
    if (busy.current) return
    busy.current = true
    setPending(request.id)
    setNotice('')
    setError('')
    try {
      const token = await getToken()
      if (!token) throw new ApiError(401, 'unauthorized', 'The session has ended.')
      const result = await decideJoinRequest(postId, request.id, decision, token)
      if (result.status === 'approved') setNotice('Đã duyệt nhóm của ' + result.requester_name + '.')
      else if (result.status === 'rejected') setNotice('Yêu cầu của ' + result.requester_name + ' đã bị từ chối.')
      else if (result.status === 'invalid') setError('Yêu cầu đã hết hiệu lực. Danh sách đã được cập nhật.')
    } catch (failure) {
      if (failure instanceof ApiError && failure.status === 401) void signOut()
      else setError(generalMessage(failure))
    } finally {
      list.reload()
      onChanged()
      busy.current = false
      setPending(null)
    }
  }

  const data = list.data
  const loadedAt = list.loadedAt
  const count = data?.requests.filter((request) => request.status === 'pending').length ?? 0
  return (
    <section className="host-requests" aria-labelledby="requests-title">
      <h2 id="requests-title" className="card__title">Yêu cầu tham gia{data ? ' (' + count + ' chờ duyệt)' : ''}</h2>
      {notice && <FormMessage kind="success">{notice}</FormMessage>}
      {error && <FormMessage kind="error">{error}</FormMessage>}
      {(list.loading || sessionEnded) && <LoadingState label="Đang tải yêu cầu tham gia…" />}
      {list.error != null && !sessionEnded && <LoadError error={list.error} what="yêu cầu tham gia" onRetry={list.reload} />}
      {data && loadedAt !== null && (
        data.requests.length ? (
          <div className="join-table-wrap card">
            <table className="join-table join-table--host" role="table" aria-label="Yêu cầu vào kèo">
              <thead><tr role="row">
                {['Người gửi', 'Nhóm', 'Lời nhắn', 'Trạng thái', 'Thao tác'].map((label) => (
                  <th key={label} scope="col" role="columnheader">{label}</th>
                ))}
              </tr></thead>
              <tbody>{data.requests.map((request) => {
                const tooLarge = request.group_size > data.post.remaining
                const canReview = request.status === 'pending' && data.post.recruitment_status === 'recruiting'
                const locked = pending !== null || list.refreshing
                return (
                  <tr key={request.id} role="row">
                    <td role="cell" data-label="Người gửi">
                      <strong>{request.requester_name}</strong>
                      <span className="field__hint join-meta">{skillRangeLabel(request.group_skill_min, request.group_skill_max)}</span>
                      <RequestContact request={request} serverTime={data.server_time} loadedAt={loadedAt} />
                    </td>
                    <td role="cell" data-label="Nhóm">{request.group_size} người</td>
                    <td role="cell" data-label="Lời nhắn" className="join-message">{request.message ?? '—'}</td>
                    <td role="cell" data-label="Trạng thái"><RequestStatus status={request.status} /></td>
                    <td role="cell" data-label="Thao tác">
                      {canReview ? <>
                        <div className="join-actions">
                          <button type="button" className="button button--primary"
                            aria-label={'Duyệt ' + request.requester_name} disabled={locked || tooLarge}
                            onClick={() => void decide(request, 'approve')}>Duyệt</button>
                          <button type="button" className="button button--text"
                            aria-label={'Từ chối ' + request.requester_name} disabled={locked}
                            onClick={() => void decide(request, 'reject')}>Từ chối</button>
                        </div>
                        {tooLarge && <p className="field__hint">Nhóm cần {request.group_size} chỗ, còn {data.post.remaining} chỗ.</p>}
                      </> : '—'}
                    </td>
                  </tr>
                )
              })}</tbody>
            </table>
          </div>
        ) : <p className="card join-empty">Chưa có yêu cầu tham gia.</p>
      )}
    </section>
  )
}
