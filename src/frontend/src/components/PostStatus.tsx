import type { Post } from '../api/posts'
import { COURT_STATUS, RECRUITMENT_STATUS, type StatusTone } from '../lib/posts'
import { BanIcon, CheckCircleIcon, ClockIcon, UsersIcon } from './Icons'

const TONE_ICON: Record<StatusTone, typeof ClockIcon> = {
  held: ClockIcon,
  secured: CheckCircleIcon,
  recruiting: UsersIcon,
  full: CheckCircleIcon,
  off: BanIcon,
}

function StatusBadge({ label, tone, kind }: { label: string; tone: StatusTone; kind: string }) {
  const Icon = TONE_ICON[tone]
  return (
    <span className={`status-badge status-badge--${tone}`}>
      <Icon className="status-badge__icon" />
      <span className="visually-hidden">{kind}: </span>
      {label}
    </span>
  )
}

/**
 * The court status and the recruitment status of a post (FR-32, SRS Table 5.3b), each with text
 * and an icon, never colour alone (NFR-05). Both come from the server (BR-19).
 */
export function CourtStatusBadge({ status }: { status: Post['court_status'] }) {
  const court = COURT_STATUS[status]
  return <StatusBadge kind="Tình trạng sân" label={court.label} tone={court.tone} />
}

export function PostStatus({ post }: { post: Post }) {
  const recruitment = RECRUITMENT_STATUS[post.recruitment_status]
  return (
    <span className="status-badges">
      <CourtStatusBadge status={post.court_status} />
      <StatusBadge kind="Tuyển người" label={recruitment.label} tone={recruitment.tone} />
    </span>
  )
}
