import type { SelectedInterval } from '../routes'
import type { SkillLevel } from './accounts'
import { apiRequest } from './client'

// F06 recruitment posts with court holds (src/backend/README.md, "Recruitment posts (F06)").
// Creating and editing send multipart/form-data, because a post may carry up to three images.

export type PostCourtStatus = 'held' | 'court_secured' | 'hold_expired' | 'court_canceled'
export type RecruitmentStatus = 'recruiting' | 'full' | 'closed'

export type PostImage = { id: number; position: number; path: string }

/** A post as the API shows it; statuses are derived by server time on every read (BR-19). */
export type Post = {
  id: number
  title: string
  description: string | null
  court: { id: number; name: string }
  start: string
  end: string
  skill_min: SkillLevel
  skill_max: SkillLevel
  host_group_headcount: number // h, including the host
  additional_places: number // a, the places to fill
  approved_headcount: number // q
  planned_total: number // N = h + a
  remaining: number // r = a - q
  court_status: PostCourtStatus
  recruitment_status: RecruitmentStatus
  hold_expires_at: string | null // null once the hold became a booking (F09)
  images: PostImage[]
  host: { display_name: string } // BR-16: never contact data
  is_host: boolean
  created_at: string
  updated_at: string | null
}

/** What publishing would hold now (M-03): deadline and price by the server clock (BR-05, BR-07). */
export type HoldPreview = {
  court_id: number
  start: string
  end: string
  expires_at: string
  total_price: number
  valid_holds: number
  hold_limit: number
}

/** The fields a host enters, as typed in the form (the server validates them again). */
export type PostFieldValues = {
  title: string
  description: string
  skill_min: string
  skill_max: string
  host_group_headcount: string
  additional_places: string
}

export type PostField = keyof PostFieldValues

function intervalQuery(interval: SelectedInterval): string {
  return new URLSearchParams({
    court_id: String(interval.courtId),
    start: interval.start,
    end: interval.end,
  }).toString()
}

/** M-03: the hold deadline and price a post on this interval would get now; writes nothing. */
export function fetchHoldPreview(token: string, interval: SelectedInterval, signal?: AbortSignal): Promise<HoldPreview> {
  return apiRequest<HoldPreview>(`/holds/preview?${intervalQuery(interval)}`, { token, signal })
}

/** UC-08: create the post and hold its court interval in one operation (FR-31). */
export function createPost(token: string, interval: SelectedInterval, values: PostFieldValues, images: readonly File[]): Promise<Post> {
  const form = new FormData()
  form.set('court_id', String(interval.courtId))
  form.set('start', interval.start)
  form.set('end', interval.end)
  for (const [name, value] of Object.entries(values)) form.set(name, value)
  for (const image of images) form.append('images', image)
  return apiRequest<Post>('/posts', { method: 'POST', token, body: form })
}

/** FR-32: a post by id; with a token, `is_host` tells the host's own view apart. */
export function fetchPost(postId: number, token: string | null, signal?: AbortSignal): Promise<Post> {
  return apiRequest<Post>(`/posts/${postId}`, { token, signal })
}

/**
 * UC-09: the posts accepting requests, filtered and sorted by the server (FR-36–FR-38).
 * `query` comes from filterParams (lib/board.ts). The board is public, so no token is sent.
 */
export function fetchBoard(query: string, signal?: AbortSignal): Promise<Post[]> {
  return apiRequest<Post[]>(query ? `/posts?${query}` : '/posts', { signal })
}

/** M-05: the posts the player hosts, latest session first. */
export function fetchMyPosts(token: string, signal?: AbortSignal): Promise<Post[]> {
  return apiRequest<Post[]>('/me/posts', { token, signal })
}

/**
 * UC-18: only the fields present in `changes` are sent, so only they change; an empty
 * description removes it. The court, time and hold deadline are never sent (BR-22).
 */
export function editPost(
  token: string,
  postId: number,
  changes: Partial<PostFieldValues>,
  images: readonly File[],
  removeImageIds: readonly number[],
): Promise<Post> {
  const form = new FormData()
  for (const [name, value] of Object.entries(changes)) form.set(name, value)
  for (const image of images) form.append('images', image)
  for (const id of removeImageIds) form.append('remove_image_ids', String(id))
  return apiRequest<Post>(`/posts/${postId}`, { method: 'PATCH', token, body: form })
}
