import type { SkillLevel } from '../api/accounts'
import type { Post, PostCourtStatus, PostField, PostFieldValues, RecruitmentStatus } from '../api/posts'
import { config } from '../config'
import { skillOptionLabel } from './skills'

// Display rules of recruitment posts (F06). Statuses come from the server on every read (BR-19);
// the page never derives them from the browser clock (NFR-07).

export type StatusTone = 'held' | 'secured' | 'off' | 'recruiting' | 'full'

/** Court status of a post (SRS Table 5.3b). FR-32: Held must say the court is not booked yet. */
export const COURT_STATUS: Record<PostCourtStatus, { label: string; tone: StatusTone }> = {
  held: { label: 'Đang giữ sân – chưa đặt sân', tone: 'held' },
  court_secured: { label: 'Đã đặt sân', tone: 'secured' },
  hold_expired: { label: 'Hết hạn giữ sân', tone: 'off' },
  court_canceled: { label: 'Sân đã bị hủy', tone: 'off' },
}

/** Recruitment status of a post (BR-19). */
export const RECRUITMENT_STATUS: Record<RecruitmentStatus, { label: string; tone: StatusTone }> = {
  recruiting: { label: 'Đang tuyển', tone: 'recruiting' },
  full: { label: 'Đủ người', tone: 'full' },
  closed: { label: 'Đã đóng', tone: 'off' },
}

/** BR-22: only a Recruiting or Full post can be edited (Closed covers an expired hold and play). */
export function isEditable(post: Post): boolean {
  return post.recruitment_status !== 'closed'
}

/** Why a Closed post cannot be edited any more (UC-18 E1). */
export function closedReason(post: Post): string {
  if (post.court_status === 'hold_expired') return 'Sân đã hết hạn giữ tạm nên kèo đã đóng.'
  if (post.court_status === 'court_canceled') return 'Lịch đặt sân của kèo đã bị hủy nên kèo đã đóng.'
  return 'Đã đến giờ chơi nên kèo đã đóng.'
}

/** "Mức 3 – Trung bình (TB) đến Mức 5 – Khá", or one level. */
export function skillRangeLabel(low: SkillLevel, high: SkillLevel): string {
  return low === high ? skillOptionLabel(low) : `${skillOptionLabel(low)} đến ${skillOptionLabel(high)}`
}

/**
 * Public URL of an image in the post-images bucket. The API returns only the object path; the
 * browser's own Supabase URL is used, because the API may reach Supabase by another host name.
 */
export function imageUrl(path: string): string {
  const base = config.supabaseUrl.replace(/\/+$/, '')
  const encoded = path.split('/').map(encodeURIComponent).join('/')
  return `${base}/storage/v1/object/public/post-images/${encoded}`
}

/** The fields of a post in form order (the first invalid one gets the focus). */
export const POST_FIELDS: readonly PostField[] = [
  'title',
  'description',
  'skill_min',
  'skill_max',
  'host_group_headcount',
  'additional_places',
]

/** The form values of a stored post (UC-18 step 1). */
export function postFieldValues(post: Post): PostFieldValues {
  return {
    title: post.title,
    description: post.description ?? '',
    skill_min: String(post.skill_min),
    skill_max: String(post.skill_max),
    host_group_headcount: String(post.host_group_headcount),
    additional_places: String(post.additional_places),
  }
}

export const EMPTY_POST_FIELDS: PostFieldValues = {
  title: '',
  description: '',
  skill_min: '',
  skill_max: '',
  host_group_headcount: '',
  additional_places: '',
}
