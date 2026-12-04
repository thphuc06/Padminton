import { useCallback, useEffect } from 'react'
import { Link, useSearchParams } from 'react-router'

import { ApiError } from '../api/client'
import { fetchMyPosts, type Post } from '../api/posts'
import { useApiData } from '../api/useApiData'
import { useAuth } from '../auth/context'
import { ClockIcon, CourtIcon, UsersIcon } from '../components/Icons'
import { LoadError } from '../components/LoadError'
import { LoadingState } from '../components/LoadingState'
import { PostStatus } from '../components/PostStatus'
import { dateTimeLabel, shortDateLabel, timeOf, venueDateOf } from '../lib/format'
import { useAutoRefresh } from '../lib/useAutoRefresh'
import { usePageTitle } from '../lib/usePageTitle'
import { myMatchUrl, PATHS } from '../routes'

type Tab = 'hosted' | 'requests'

/**
 * M-05 My matches. F06 lists the posts the player hosts (latest session first, as the API
 * returns them); F08 adds the tab of the join requests the player has sent (FR-40). The tab
 * lives in the URL (?tab=requests), so a reload or a shared link keeps it.
 */
export function MyMatchesPage() {
  const [params] = useSearchParams()
  const tab: Tab = params.get('tab') === 'requests' ? 'requests' : 'hosted'
  usePageTitle('Kèo của tôi')

  return (
    <section className="page">
      <h1 className="page__title">Kèo của tôi</h1>
      <nav className="tabs tabs--page" aria-label="Loại kèo">
        <Link to={PATHS.myMatches} className="tabs__tab" aria-current={tab === 'hosted' ? 'page' : undefined}>
          Kèo tôi làm chủ
        </Link>
        <Link
          to={`${PATHS.myMatches}?tab=requests`}
          className="tabs__tab"
          aria-current={tab === 'requests' ? 'page' : undefined}
        >
          Yêu cầu đã gửi
        </Link>
      </nav>
      {tab === 'hosted' ? <HostedMatches /> : <SentRequests />}
    </section>
  )
}

function HostedMatches() {
  const { getToken, signOut } = useAuth()
  const load = useCallback(
    async (signal: AbortSignal) => {
      const token = await getToken()
      if (!token) throw new ApiError(401, 'unauthorized', 'The session has ended.')
      return fetchMyPosts(token, signal)
    },
    [getToken],
  )
  const posts = useApiData('my-posts', load)
  useAutoRefresh(posts.reload) // statuses change at hold deadlines and start times (BR-19)

  const sessionEnded = posts.error instanceof ApiError && posts.error.status === 401
  useEffect(() => {
    if (sessionEnded) void signOut() // RequireAuth sends the user to log in and back here
  }, [sessionEnded, signOut])

  if (posts.loading || sessionEnded) return <LoadingState label="Đang tải kèo của bạn…" />
  if (posts.error || !posts.data) return <LoadError error={posts.error} what="kèo của bạn" onRetry={posts.reload} />

  if (posts.data.length === 0) {
    return (
      <div className="empty-state card">
        <p>Bạn chưa tạo kèo nào.</p>
        <p className="muted">
          Chọn một sân, chọn các khung giờ trống liền nhau rồi bấm “Tạo kèo” để tìm thêm người chơi.
        </p>
        <Link className="button button--primary" to={PATHS.home}>
          Chọn sân để tạo kèo
        </Link>
      </div>
    )
  }

  return (
    <>
      <p className="result-count muted" aria-live="polite">
        {posts.data.length} kèo
      </p>
      <ul className="match-list">
        {posts.data.map((post) => (
          <MatchCard key={post.id} post={post} />
        ))}
      </ul>
    </>
  )
}

function MatchCard({ post }: { post: Post }) {
  return (
    <li className="card match-card">
      <div className="match-card__head">
        <h2 className="match-card__title">{post.title}</h2>
        <PostStatus post={post} />
      </div>
      <ul className="fact-list fact-list--compact">
        <li>
          <CourtIcon className="inline-icon" />
          <span>{post.court.name}</span>
        </li>
        <li>
          <ClockIcon className="inline-icon" />
          <span>
            {shortDateLabel(venueDateOf(post.start))} · {timeOf(post.start)}–{timeOf(post.end)}
          </span>
        </li>
        <li>
          <UsersIcon className="inline-icon" />
          <span>
            Còn {post.remaining}/{post.additional_places} chỗ · tổng {post.planned_total} người
          </span>
        </li>
      </ul>
      {post.court_status === 'held' && post.hold_expires_at && (
        <p className="match-card__deadline">Giữ sân tạm đến {dateTimeLabel(post.hold_expires_at)}</p>
      )}
      <Link className="button button--ghost match-card__link" to={myMatchUrl(post.id)}>
        Quản lý kèo<span className="visually-hidden"> {post.title}</span>
      </Link>
    </li>
  )
}

function SentRequests() {
  return (
    <div className="placeholder card">
      <p className="placeholder__tag">M-05 · F08</p>
      <p>Các yêu cầu tham gia bạn đã gửi và trạng thái của từng yêu cầu sẽ hiển thị ở đây.</p>
      <p className="muted">Phần này đang được phát triển và sẽ có trong bản cập nhật tới.</p>
    </div>
  )
}
