import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import type { AuthError } from '@supabase/supabase-js'

import { fetchOwnProfile, type Profile } from '../api/accounts'
import { ApiError } from '../api/client'
import { supabase } from '../lib/supabase'
import { AuthContext, SignInError, type AuthStatus, type AuthValue } from './context'

type State = { status: AuthStatus; profile: Profile | null }

const SIGNED_OUT: State = { status: 'signed_out', profile: null }

function failureOf(error: AuthError) {
  if (error.status === 429) return 'rate_limited' as const
  if (!error.status || error.name === 'AuthRetryableFetchError') return 'network' as const
  return 'invalid_credentials' as const
}

/**
 * Session state for the whole app (UC-02, UC-03). Supabase Auth keeps the session in this
 * browser; after every log-in or reload the profile and role are loaded from GET /me.
 */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<State>(supabase ? { status: 'loading', profile: null } : SIGNED_OUT)
  const [attempt, setAttempt] = useState(0)

  // The account whose profile is on screen, for the session listener below.
  const accountId = useRef<string | null>(null)
  useEffect(() => {
    accountId.current = state.profile?.id ?? null
  }, [state.profile])

  useEffect(() => {
    if (!supabase) return
    const client = supabase
    const controller = new AbortController()
    let active = true

    async function restore(): Promise<void> {
      const { data } = await client.auth.getSession()
      const token = data.session?.access_token
      if (!active) return
      if (!token) {
        setState(SIGNED_OUT)
        return
      }
      try {
        const profile = await fetchOwnProfile(token, controller.signal)
        if (active) setState({ status: 'signed_in', profile })
      } catch (error) {
        if (!active || controller.signal.aborted) return
        if (error instanceof ApiError && error.status === 401) {
          // The token is no longer valid or the account has no profile: start again.
          await client.auth.signOut({ scope: 'local' })
          setState(SIGNED_OUT)
        } else {
          setState({ status: 'error', profile: null })
        }
      }
    }

    void restore()
    const { data: listener } = client.auth.onAuthStateChange((event, session) => {
      if (!active) return
      if (event === 'SIGNED_OUT') {
        // The session ended in another tab or cannot be refreshed any more.
        setState(SIGNED_OUT)
      } else if (session && accountId.current && session.user.id !== accountId.current) {
        // Another tab logged in with another account: load its profile and role (FR-03).
        // The loading state also unmounts forms that still hold the previous account's values.
        setState({ status: 'loading', profile: null })
        setAttempt((n) => n + 1)
      }
    })
    return () => {
      active = false
      controller.abort()
      listener.subscription.unsubscribe()
    }
  }, [attempt])

  const signIn = useCallback(async (email: string, password: string): Promise<Profile> => {
    if (!supabase) throw new SignInError('not_configured')
    const { data, error } = await supabase.auth.signInWithPassword({ email: email.trim(), password })
    if (error || !data.session) throw new SignInError(error ? failureOf(error) : 'invalid_credentials')
    try {
      const profile = await fetchOwnProfile(data.session.access_token)
      setState({ status: 'signed_in', profile })
      return profile
    } catch (profileError) {
      // Never keep a session whose role is unknown (FR-03).
      await supabase.auth.signOut({ scope: 'local' })
      const noProfile = profileError instanceof ApiError && profileError.status === 401
      throw new SignInError(noProfile ? 'no_profile' : 'network')
    }
  }, [])

  const signOut = useCallback(async (): Promise<void> => {
    try {
      // scope "local": only this device (UC-03); works offline too (UC-03 E1).
      await supabase?.auth.signOut({ scope: 'local' })
    } finally {
      setState(SIGNED_OUT)
    }
  }, [])

  const getToken = useCallback(async (): Promise<string | null> => {
    if (!supabase) return null
    const { data } = await supabase.auth.getSession()
    return data.session?.access_token ?? null
  }, [])

  const setProfile = useCallback((profile: Profile) => {
    setState({ status: 'signed_in', profile })
  }, [])

  const retry = useCallback(() => {
    setState({ status: 'loading', profile: null })
    setAttempt((n) => n + 1)
  }, [])

  const value = useMemo<AuthValue>(
    () => ({ ...state, signIn, signOut, getToken, setProfile, retry }),
    [state, signIn, signOut, getToken, setProfile, retry],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
