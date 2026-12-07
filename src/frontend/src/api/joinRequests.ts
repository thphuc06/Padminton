import type { SkillLevel } from './accounts'
import { apiRequest } from './client'
import type { Post } from './posts'

export type JoinStatus = 'pending' | 'approved' | 'rejected' | 'invalid'
export type JoinDecision = 'approve' | 'reject'
export type JoinPost = Pick<Post,
  'id' | 'title' | 'start' | 'end' | 'court_status' | 'recruitment_status' |
  'hold_expires_at' | 'planned_total' | 'approved_headcount' | 'remaining'
> & { host_name: string; court_name: string }

export type JoinRequest = {
  id: number
  post: JoinPost
  requester_name: string
  group_size: number
  skill_snapshot: SkillLevel
  group_skill_min: SkillLevel
  group_skill_max: SkillLevel
  message: string | null
  status: JoinStatus
  contact_phone: string | null
}

export type JoinFields = {
  group_size: number
  group_skill_min: number | null
  group_skill_max: number | null
  message: string | null
}

export type MyRequests = { requests: JoinRequest[]; server_time: string }
export type HostRequests = MyRequests & { post: JoinPost }

export function fetchMyRequests(token: string, signal: AbortSignal, postId?: number) {
  const query = postId === undefined ? '' : '?post_id=' + postId
  return apiRequest<MyRequests>('/me/join-requests' + query, { token, signal })
}

export function fetchHostRequests(postId: number, token: string, signal: AbortSignal) {
  return apiRequest<HostRequests>('/posts/' + postId + '/join-requests', { token, signal })
}

export function submitJoinRequest(postId: number, fields: JoinFields, token: string) {
  return apiRequest<JoinRequest>('/posts/' + postId + '/join-requests', {
    method: 'POST', body: fields, token,
  })
}

export function decideJoinRequest(postId: number, requestId: number, decision: JoinDecision, token: string) {
  return apiRequest<JoinRequest>('/posts/' + postId + '/join-requests/' + requestId + '/decision', {
    method: 'POST', body: { decision }, token,
  })
}
