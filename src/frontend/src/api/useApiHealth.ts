import { useEffect, useState } from 'react'

import { config } from '../config'

// The free Render service sleeps after 15 minutes idle and may need up to 90 s to wake
// (PA3 DG-05, NFR-09). We keep polling /health and show a loading state meanwhile.
const WAKE_TIMEOUT_MS = 120_000
const RETRY_DELAY_MS = 3_000
const REQUEST_TIMEOUT_MS = 10_000

export type ApiHealth =
  | { state: 'waking'; elapsedSeconds: number }
  | { state: 'up'; commit: string | null }
  | { state: 'down'; reason: string }

export function useApiHealth(): ApiHealth {
  const [health, setHealth] = useState<ApiHealth>({ state: 'waking', elapsedSeconds: 0 })

  useEffect(() => {
    const controller = new AbortController()
    const startedAt = Date.now()
    const ticker = window.setInterval(() => {
      setHealth((current) =>
        current.state === 'waking'
          ? { state: 'waking', elapsedSeconds: Math.floor((Date.now() - startedAt) / 1000) }
          : current,
      )
    }, 1_000)

    async function poll(): Promise<void> {
      while (!controller.signal.aborted) {
        try {
          const response = await fetch(`${config.apiBaseUrl}/health`, {
            signal: AbortSignal.any([controller.signal, AbortSignal.timeout(REQUEST_TIMEOUT_MS)]),
          })
          if (response.ok) {
            const body = (await response.json()) as { commit?: string | null }
            setHealth({ state: 'up', commit: body.commit ?? null })
            return
          }
        } catch {
          // The API is still waking up or unreachable: retry below.
        }
        if (controller.signal.aborted) return
        if (Date.now() - startedAt > WAKE_TIMEOUT_MS) {
          setHealth({ state: 'down', reason: 'The server did not respond in time.' })
          return
        }
        await new Promise((resolve) => window.setTimeout(resolve, RETRY_DELAY_MS))
      }
    }

    void poll().finally(() => window.clearInterval(ticker))
    return () => {
      controller.abort()
      window.clearInterval(ticker)
    }
  }, [])

  return health
}
