import { useState } from 'react'
import { Link, useParams } from 'react-router'
import * as api from '../api/client'
import type { Handover as HandoverData } from '../api/client'
import { ErrorLine, Waiting } from '../components/Status'
import { useLoad } from '../components/useLoad'
import { explain } from '../errors'
import { formatTime } from '../format'

function Group({ title, items }: { title: string; items: string[] }) {
  return (
    <section>
      <h2>{title}</h2>
      {items.length === 0 ? (
        <p className="hint">Nothing.</p>
      ) : (
        <ul>
          {items.map((t, i) => (
            <li key={i}>{t}</li>
          ))}
        </ul>
      )}
    </section>
  )
}

export default function Handover() {
  const { clientId = '' } = useParams()
  const { result, set } = useLoad(() => api.getHandover(clientId), `handover-${clientId}`)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function acknowledge(h: HandoverData) {
    setBusy(true)
    setError(null)
    try {
      set(await api.acknowledgeHandover(h.id))
    } catch (e) {
      setError(explain(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <p>
        <Link to="/">← My visits</Link>
      </p>
      <h1>Handover</h1>
      <Waiting result={result}>
        {(h) => (
          <>
            <p className="hint">
              Built {formatTime(h.created_at)} from {h.entry_ids.length} approved{' '}
              {h.entry_ids.length === 1 ? 'entry' : 'entries'}. Drafts are never included.
            </p>
            <Group title="What changed" items={h.changes} />
            <Group title="Open items" items={h.open_items} />
            <Group title="Watch" items={h.watch_items} />
            <ErrorLine message={error} />
            {h.acknowledged_at ? (
              <p className="notice">Acknowledged {formatTime(h.acknowledged_at)}.</p>
            ) : (
              <button className="primary" disabled={busy} onClick={() => void acknowledge(h)}>
                Acknowledge handover
              </button>
            )}
          </>
        )}
      </Waiting>
    </>
  )
}
