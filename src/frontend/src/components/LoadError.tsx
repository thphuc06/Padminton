import { loadErrorMessage } from '../lib/messages'
import { RefreshIcon } from './Icons'

/**
 * A failed read with a retry button (UC-04 E1). Nothing of unknown status is shown meanwhile:
 * no slot is ever labelled Available unless the server said so.
 */
export function LoadError({ error, what, onRetry }: { error: unknown; what: string; onRetry: () => void }) {
  return (
    <div className="load-error card" role="alert">
      <p>{loadErrorMessage(error, what)}</p>
      <button type="button" className="button button--ghost" onClick={onRetry}>
        <RefreshIcon /> Thử lại
      </button>
    </div>
  )
}
