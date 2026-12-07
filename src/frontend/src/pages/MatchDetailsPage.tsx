import { useCallback, useEffect } from 'react'
import { Link, useLocation, useParams } from 'react-router'

import { ApiError } from '../api/client'
import { fetchPost, type Post } from '../api/posts'
import { useApiData } from '../api/useApiData'
import { useAuth } from '../auth/context'
import { CalendarIcon, ChevronRightIcon, ClockIcon, CourtIcon, InfoIcon, UsersIcon } from '../components/Icons'
import { JoinPanel } from '../components/JoinPanel'
import { LoadError } from '../components/LoadError'
import { LoadingState } from '../components/LoadingState'
import { PlacesMeter } from '../components/PlacesMeter'
import { PostStatus } from '../components/PostStatus'
import { dateTimeLabel, initials, longDateLabel, timeOf, venueDateOf } from '../lib/format'
import { imageUrl, skillRangeLabel } from '../lib/posts'
import { SELF_REPORTED_NOTE } from '../lib/skills'
import { useAutoRefresh } from '../lib/useAutoRefresh'
import { usePageTitle } from '../lib/usePageTitle'
import { parsePostId, PATHS } from '../routes'

/** M-02 Match details (UC-09 step 5). Public: the fields of BR-16, never contact data. */
export function MatchDetailsPage() {
  const { postId } = useParams()
  const id = parsePostId(postId)
  if (id === null) return <PostNotFound />
  return <MatchDetails key={id} postId={id} />
}

function PostNotFound() {
  usePageTitle('Không tìm thấy kèo')
  return (
    <section className="page page--narrow">
      <h1 className="page__title">Không tìm thấy kèo</h1>
      <p>Kèo này không tồn tại hoặc đường dẫn đã thay đổi.</p>
      <Link className="button button--primary" to={PATHS.matches}>
        Xem kèo đang tuyển
      </Link>
    </section>
  )
}

function MatchDetails({ postId }: { postId: number }) {
  const { status, profile, getToken, signOut } = useAuth()
  const location = useLocation()
  const board = (location.state as { board?: string } | null)?.board
  const signedIn = status === 'signed_in'

  // A signed-in reader sends the token, so the server can mark the host's own post.
  const load = useCallback(
    async (signal: AbortSignal) => fetchPost(postId, signedIn ? await getToken() : null, signal),
    [postId, signedIn, getToken],
  )
  const data = useApiData(`post:${postId}:${profile?.id ?? 'guest'}`, load)
  const { reload } = data
  // UC-09 E1: a post that has just become Full or Closed shows its new status.
  useAutoRefresh(reload)

  // The page is public: an ended session is signed out and the post is read again as a guest.
  const sessionEnded = data.error instanceof ApiError && data.error.status === 401
  useEffect(() => {
    if (sessionEnded) void signOut()
  }, [sessionEnded, signOut])

  const post = data.data
  usePageTitle(post?.title ?? 'Chi tiết kèo')

  if (data.error instanceof ApiError && data.error.status === 404) return <PostNotFound />

  return (
    <section className="page">
      <nav className="breadcrumb" aria-label="Đường dẫn">
        <ol>
          <li>
            <Link to={board ? `${PATHS.matches}?${board}` : PATHS.matches}>Kèo</Link>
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
            <h1 className="page__title">Chi tiết kèo</h1>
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
              <p className="board-host muted">
                <span className="avatar" aria-hidden="true">
                  {initials(post.host.display_name)}
                </span>
                Chủ kèo: {post.host.display_name} · nhóm {post.host_group_headcount} người
              </p>
              <PostStatus post={post} />
            </div>
          </header>

          <div className="match-layout match-layout--detail">
            <div className="match-side">
              <SessionCard post={post} />
              {(post.description || post.images.length > 0) && <AboutCard post={post} />}
            </div>
            <JoinPanel post={post} onPostChange={reload} />
          </div>
        </>
      )}
    </section>
  )
}

function SessionCard({ post }: { post: Post }) {
  const slots = Math.round((Date.parse(post.end) - Date.parse(post.start)) / 3_600_000)
  return (
    <article className="card match-details" aria-labelledby="session-title">
      <h2 id="session-title" className="card__title">
        Thông tin kèo
      </h2>
      <ul className="fact-list">
        <li>
          <CalendarIcon className="inline-icon" />
          <span>{longDateLabel(venueDateOf(post.start))}</span>
        </li>
        <li>
          <ClockIcon className="inline-icon" />
          <span>
            {timeOf(post.start)}–{timeOf(post.end)} ({slots} khung giờ)
          </span>
        </li>
        <li>
          <CourtIcon className="inline-icon" />
          <span>{post.court.name}</span>
        </li>
        <li>
          <UsersIcon className="inline-icon" />
          <span>
            Trình độ nhận vào: {skillRangeLabel(post.skill_min, post.skill_max)}
            <span className="muted fact-list__note">{SELF_REPORTED_NOTE}</span>
          </span>
        </li>
      </ul>
      <PlacesMeter post={post} />
      <CourtNotice post={post} />
    </article>
  )
}

/** FR-32, BR-08: say plainly whether the session has a court. */
function CourtNotice({ post }: { post: Post }) {
  if (post.court_status === 'held') {
    return (
      <p className="notice notice--warning">
        <InfoIcon className="inline-icon" />
        <span>
          <strong>Sân đang giữ – chưa đặt chính thức.</strong> Hết hạn giữ lúc{' '}
          <strong>{post.hold_expires_at ? dateTimeLabel(post.hold_expires_at) : '—'}</strong>. Nếu chủ kèo không xác
          nhận đặt sân trước đó, khung giờ được trả lại và kèo sẽ đóng.
        </span>
      </p>
    )
  }
  if (post.court_status === 'court_secured') {
    return (
      <p className="notice notice--success">
        <InfoIcon className="inline-icon" />
        <span>Sân đã được đặt cho kèo này.</span>
      </p>
    )
  }
  return (
    <p className="notice notice--off">
      <InfoIcon className="inline-icon" />
      <span>
        {post.court_status === 'hold_expired'
          ? 'Kèo không còn sân: hạn giữ sân đã qua mà chưa xác nhận đặt sân.'
          : 'Kèo không còn sân: lịch đặt sân của kèo đã bị hủy.'}
      </span>
    </p>
  )
}

function AboutCard({ post }: { post: Post }) {
  return (
    <section className="card match-details" aria-labelledby="about-title">
      <h2 id="about-title" className="card__title">
        Giới thiệu kèo
      </h2>
      {post.description && <p className="match-details__description">{post.description}</p>}
      {post.images.length > 0 && (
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
      )}
    </section>
  )
}
