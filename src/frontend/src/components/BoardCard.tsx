import { Link } from 'react-router'

import type { Post } from '../api/posts'
import { shortSkillRange } from '../lib/board'
import { dateTimeLabel, initials, shortDateLabel, timeOf, venueDateOf } from '../lib/format'
import { matchUrl } from '../routes'
import { CalendarIcon, CourtIcon, UsersIcon } from './Icons'
import { PostStatus } from './PostStatus'
import { PlacesMeter } from './PlacesMeter'

/**
 * One post of M-01: title, host name, session, court, accepted levels (self-reported, NFR-16),
 * statuses, hold deadline, headcount and places left (FR-32, BR-16: never contact data).
 * `board` is the board's query string, so M-02 can lead back to the same filters.
 */
export function BoardCard({ post, board }: { post: Post; board: string }) {
  return (
    <li className="card match-card">
      <div className="match-card__head">
        <h2 className="match-card__title">{post.title}</h2>
        <p className="board-host muted">
          <span className="avatar" aria-hidden="true">
            {initials(post.host.display_name)}
          </span>
          Chủ kèo: {post.host.display_name}
        </p>
      </div>
      <ul className="fact-list fact-list--compact">
        <li>
          <CalendarIcon className="inline-icon" />
          <span>
            {shortDateLabel(venueDateOf(post.start))} · {timeOf(post.start)}–{timeOf(post.end)}
          </span>
        </li>
        <li>
          <CourtIcon className="inline-icon" />
          <span>{post.court.name}</span>
        </li>
        <li>
          <UsersIcon className="inline-icon" />
          <span>
            Trình độ {shortSkillRange(post.skill_min, post.skill_max)} <span className="muted">(tự khai)</span>
          </span>
        </li>
      </ul>
      <PostStatus post={post} />
      {post.court_status === 'held' && post.hold_expires_at && (
        <p className="match-card__deadline board-deadline">Giữ sân tạm đến {dateTimeLabel(post.hold_expires_at)}</p>
      )}
      <PlacesMeter post={post} />
      <Link className="button button--ghost match-card__link" to={matchUrl(post.id)} state={{ board }}>
        Xem kèo<span className="visually-hidden"> {post.title}</span>
      </Link>
    </li>
  )
}
