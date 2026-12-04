import { apiRequest } from './client'

// F01 endpoints (src/backend/app/api/routes/accounts.py). JSON fields are snake_case.

export type Role = 'player' | 'admin'
export type SkillLevel = 1 | 2 | 3 | 4 | 5

export type Profile = {
  id: string
  email: string
  display_name: string
  role: Role
  phone: string | null
  skill_level: SkillLevel | null
  created_at: string
}

export type Registration = {
  email: string
  password: string
  display_name: string
  phone: string
  skill_level: number | null
}

export type ProfileChanges = { phone?: string; skill_level?: number }

/** UC-01: create a player account. The password is sent once, over HTTPS. */
export function registerAccount(data: Registration): Promise<Profile> {
  return apiRequest<Profile>('/auth/register', { method: 'POST', body: data })
}

/** The signed-in user's profile and role (FR-03: the role comes from the server). */
export function fetchOwnProfile(token: string, signal?: AbortSignal): Promise<Profile> {
  return apiRequest<Profile>('/me', { token, signal })
}

/** UC-13: change the contact phone and/or the self-reported skill level. */
export function updateOwnProfile(token: string, changes: ProfileChanges): Promise<Profile> {
  return apiRequest<Profile>('/me/profile', { method: 'PATCH', token, body: changes })
}
