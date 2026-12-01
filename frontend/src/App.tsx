import { useEffect, useState } from 'react'
import { getHealth, type Availability, type Health } from './api/client'
import './App.css'

// Wave 0 shell: proves the interface reaches the backend.
// Developer C replaces this with the real screens.

type State =
  | { kind: 'loading' }
  | { kind: 'ok'; health: Health }
  | { kind: 'error'; message: string }

export default function App() {
  const [state, setState] = useState<State>({ kind: 'loading' })

  useEffect(() => {
    getHealth()
      .then((health) => setState({ kind: 'ok', health }))
      .catch((error: Error) => setState({ kind: 'error', message: error.message }))
  }, [])

  return (
    <main className="shell">
      <h1>Nursing documentation and handover</h1>
      <p className="lede">MVP shell. Synthetic data only.</p>

      <section aria-live="polite">
        <h2>Backend</h2>
        {state.kind === 'loading' && <p>Checking…</p>}
        {state.kind === 'error' && (
          <p className="bad" data-testid="health">
            Not reachable: {state.message}
          </p>
        )}
        {state.kind === 'ok' && (
          <>
            <p className="good" data-testid="health">
              Reachable, status {state.health.status}
            </p>
            <table>
              <caption>Adapter behind each port</caption>
              <tbody>
                <Row port="Speech to text" value={shown(state.health.adapters.speech)} />
                <Row
                  port="Language models"
                  value={state.health.adapters.language_models.map(shown).join(', ')}
                />
                <Row port="Default model" value={state.health.adapters.default_language_model} />
                <Row port="Record store" value={state.health.adapters.records} />
                <Row port="Finding source" value={state.health.adapters.findings} />
                <Row port="Audit log" value={state.health.adapters.audit} />
              </tbody>
            </table>
          </>
        )}
      </section>
    </main>
  )
}

function shown(adapter: Availability) {
  return adapter.available ? adapter.name : `${adapter.name} (not available)`
}

function Row({ port, value }: { port: string; value: string }) {
  return (
    <tr>
      <th scope="row">{port}</th>
      <td>{value}</td>
    </tr>
  )
}
