import { createContext, useContext } from 'react'

import type { Profile } from '../api/accounts'

export type AuthStatus = 'loading' | 'signed_out' | 'signed_in' | 'error'

/** Why a log-in failed; the page shows one Vietnamese sentence for each. */
export type SignInFailure =
  | 'invalid_credentials' // never says which field is wrong (UC-02 E1, AC-04)
  | 'rate_limited'
  | 'network'
  | 'no_profile'
  | 'not_configured'

export class SignInError extends Error {
  readonly reason: SignInFailure

  constructor(reason: SignInFailure) {
    super(reason)
    this.name = 'SignInError'
    this.reason = reason
  }
}

export type AuthValue = {
  status: AuthStatus
  /** The signed-in user's profile; the role in it always comes from the server (FR-03). */
  profile: Profile | null
  signIn: (email: string, password: string) => Promise<Profile>
  /** UC-03: ends the session on this device only. */
  signOut: () => Promise<void>
  /** The current access token (refreshed by Supabase when needed), or null. */
  getToken: () => Promise<string | null>
  setProfile: (profile: Profile) => void
  /** Load the session and profile again after a network error. */
  retry: () => void
}

export const AuthContext = createContext<AuthValue | null>(null)

export function useAuth(): AuthValue {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used inside <AuthProvider>')
  return value
}
