import { useEffect } from 'react'

/** Labels and statuses follow server time (G-02 FR-08; F06 FR-33, BR-19): reload every minute. */
export const AUTO_REFRESH_MS = 60_000

/**
 * Call `reload` every minute while the tab is visible and whenever the user comes back to it.
 * Nothing on the page changes a deadline; the server decides every status (NFR-07).
 */
export function useAutoRefresh(reload: () => void, enabled = true): void {
  useEffect(() => {
    if (!enabled) return
    const timer = window.setInterval(() => {
      if (document.visibilityState === 'visible') reload()
    }, AUTO_REFRESH_MS)
    function onVisible() {
      if (document.visibilityState === 'visible') reload()
    }
    document.addEventListener('visibilitychange', onVisible)
    return () => {
      window.clearInterval(timer)
      document.removeEventListener('visibilitychange', onVisible)
    }
  }, [reload, enabled])
}
