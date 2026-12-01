import './App.css'

import { useApiHealth } from './api/useApiHealth'

// Placeholder page of the project skeleton. Feature screens (PA3 Section 6) replace it.
function App() {
  const health = useApiHealth()

  return (
    <main className="page">
      <h1>Padminton</h1>
      <p>Book a badminton court and find players to join your game.</p>

      <section className="status" role="status" aria-live="polite">
        {health.state === 'waking' && (
          <>
            <span className="spinner" aria-hidden="true" />
            <p>
              Waking up the server… This can take up to 90 seconds after a quiet period (
              {health.elapsedSeconds} s).
            </p>
          </>
        )}
        {health.state === 'up' && (
          <p>
            <strong>Server is online.</strong>
            {health.commit && <> Version {health.commit.slice(0, 7)}.</>}
          </p>
        )}
        {health.state === 'down' && (
          <p>
            <strong>Server is unavailable.</strong> {health.reason} Please reload the page.
          </p>
        )}
      </section>
    </main>
  )
}

export default App
