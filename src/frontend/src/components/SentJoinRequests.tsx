import { useEffect } from 'react'
import { Link } from 'react-router'

import { ApiError } from '../api/client'
import { fetchMyRequests } from '../api/joinRequests'
import { useApiData } from '../api/useApiData'
import { useAuth } from '../auth/context'
import { shortDateLabel, timeOf, venueDateOf } from '../lib/format'
import { useAutoRefresh } from '../lib/useAutoRefresh'
import { matchUrl, PATHS } from '../routes'
import { RequestContact, RequestStatus } from './JoinRequestStatus'
import { LoadError } from './LoadError'
import { LoadingState } from './LoadingState'
import { CourtStatusBadge } from './PostStatus'

export function SentJoinRequests() {
  const { profile, getToken, signOut } = useAuth()
  const data = useApiData(profile?.id ?? '', async (signal) => {
    const token = await getToken()
    if (!token) throw new ApiError(401, 'unauthorized', 'The session has ended.')
    return fetchMyRequests(token, signal)
  })
  useAutoRefresh(data.reload)
  const sessionEnded = data.error instanceof ApiError && data.error.status === 401
  useEffect(() => {
    if (sessionEnded) void signOut()
  }, [sessionEnded, signOut])

  if (data.loading || sessionEnded) return <LoadingState label="Đang tải yêu cầu đã gửi…" />
  if (data.error || !data.data || data.loadedAt === null) {
    return <LoadError error={data.error} what="yêu cầu đã gửi" onRetry={data.reload} />
  }
  const { requests, server_time: serverTime } = data.data
  const loadedAt = data.loadedAt
  if (!requests.length) {
    return (
      <div className="card empty-state">
        <p>Bạn chưa gửi yêu cầu tham gia nào.</p>
        <Link to={PATHS.matches} className="button button--primary">Tìm kèo</Link>
      </div>
    )
  }
  const lostCourts = requests.filter(({ status, post }) =>
    status === 'approved' && Date.parse(post.start) > Date.parse(serverTime) &&
    (post.court_status === 'hold_expired' || post.court_status === 'court_canceled'),
  )

  return (
    <section aria-label="Yêu cầu đã gửi">
      {lostCourts.map(({ id, post }) => (
        <p key={id} className="join-warning">Yêu cầu của bạn cho kèo <strong>{post.title}</strong> đã được duyệt. Kèo hiện không có sân.</p>
      ))}
      <div className="join-table-wrap card">
        <table className="join-table" role="table" aria-label="Danh sách yêu cầu đã gửi">
          <thead><tr role="row">
            {['Kèo', 'Thời gian', 'Sân', 'Số người', 'Yêu cầu của tôi', 'Thao tác'].map((label) => (
              <th key={label} scope="col" role="columnheader">{label}</th>
            ))}
          </tr></thead>
          <tbody>{requests.map((request) => {
            const post = request.post
            return (
              <tr key={request.id} role="row">
                <td role="cell" data-label="Kèo">
                  <strong>{post.title}</strong>
                  <span className="field__hint join-meta">Chủ kèo: {post.host_name}</span>
                  <RequestContact request={request} serverTime={serverTime} loadedAt={loadedAt} />
                </td>
                <td role="cell" data-label="Thời gian">
                  {shortDateLabel(venueDateOf(post.start))}
                  <span className="field__hint join-meta">{timeOf(post.start)}–{timeOf(post.end)}</span>
                </td>
                <td role="cell" data-label="Sân"><CourtStatusBadge status={post.court_status} /></td>
                <td role="cell" data-label="Số người">{request.group_size}</td>
                <td role="cell" data-label="Yêu cầu của tôi"><RequestStatus status={request.status} /></td>
                <td role="cell" data-label="Thao tác">
                  <Link className="button button--text" to={matchUrl(post.id)}>Xem kèo<span className="visually-hidden"> {post.title}</span></Link>
                </td>
              </tr>
            )
          })}</tbody>
        </table>
      </div>
    </section>
  )
}
