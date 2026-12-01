// Build-time configuration. Names are listed in the repository's .env.example.
// The anon key is public by design: Row Level Security keeps every table closed (PA3 DG-03),
// and the browser uses Supabase only to log in and out.

function read(name: keyof ImportMetaEnv): string {
  const value = import.meta.env[name]
  return typeof value === 'string' ? value : ''
}

export const config = {
  apiBaseUrl: read('VITE_API_BASE_URL').replace(/\/+$/, ''),
  supabaseUrl: read('VITE_SUPABASE_URL'),
  supabaseAnonKey: read('VITE_SUPABASE_ANON_KEY'),
} as const
