import { createClient, type SupabaseClient } from '@supabase/supabase-js'

import { config } from '../config'

// The browser uses Supabase only to log in and out (ADR-002, DG-03). Every business request
// goes to the Padminton API with the access token; tables stay closed by Row Level Security.
export const supabase: SupabaseClient | null =
  config.supabaseUrl && config.supabaseAnonKey
    ? createClient(config.supabaseUrl, config.supabaseAnonKey, {
        auth: {
          persistSession: true, // the session survives a page reload on this device
          autoRefreshToken: true,
          detectSessionInUrl: false, // no e-mail links or OAuth redirects in the MVP
        },
      })
    : null
