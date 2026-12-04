import { useCallback, useEffect, useEffectEvent, useState } from 'react'

type Result<T> = { key: string; data: T | null; error: unknown; loadedAt: number }

export type ApiData<T> = {
  /** Data for the current key; null while the first request for that key is running or failed. */
  data: T | null
  error: unknown
  /** True until the first answer (data or error) for the current key arrives. */
  loading: boolean
  /** True while a reload of the same key is running (the old data stays on screen meanwhile). */
  refreshing: boolean
  /** When the shown data was received (browser clock, display only). */
  loadedAt: number | null
  reload: () => void
}

/**
 * Load data for a key (for example "schedule?date=2026-12-08&court=1") and reload it on demand.
 * A new key starts a new request and aborts the previous one. A failed request replaces the
 * data with the error, so a screen never shows stale availability as current (UC-04 E1).
 */
export function useApiData<T>(key: string, load: (signal: AbortSignal) => Promise<T>): ApiData<T> {
  const [result, setResult] = useState<Result<T> | null>(null)
  const [version, setVersion] = useState(0)
  const [refreshing, setRefreshing] = useState(false)
  const run = useEffectEvent((signal: AbortSignal) => load(signal))

  useEffect(() => {
    const controller = new AbortController()
    run(controller.signal).then(
      (data) => {
        if (controller.signal.aborted) return
        setResult({ key, data, error: null, loadedAt: Date.now() })
        setRefreshing(false)
      },
      (error: unknown) => {
        if (controller.signal.aborted) return
        setResult({ key, data: null, error, loadedAt: Date.now() })
        setRefreshing(false)
      },
    )
    return () => controller.abort()
  }, [key, version])

  const reload = useCallback(() => {
    setRefreshing(true)
    setVersion((n) => n + 1)
  }, [])

  const current = result?.key === key ? result : null
  return {
    data: current?.data ?? null,
    error: current?.error ?? null,
    loading: current === null,
    refreshing: refreshing && current !== null,
    loadedAt: current?.loadedAt ?? null,
    reload,
  }
}
