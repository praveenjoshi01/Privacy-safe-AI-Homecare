import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import * as api from '../api/client'
import type { Handover as HandoverData } from '../api/client'
import { ErrorLine, Waiting } from '../components/Status'
import { UserLabel } from '../components/UserLabel'
import { useLoad } from '../components/useLoad'
import { explain } from '../errors'
import { clientName, formatTime } from '../format'

function Group({ title, items }: { title: string; items: string[] }) {
  return (
    <section aria-label={title}>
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

function Sources({ ids, onClient }: { ids: string[]; onClient: (name: string) => void }) {
  const entries = useLoad(() => Promise.all(ids.map((id) => api.getEntry(id))), `sources-${ids.join(',')}`)
  useEffect(() => {
    if (entries.result.state === 'ready' && entries.result.data[0]) {
      onClient(clientName(entries.result.data[0].client))
    }
  }, [entries.result, onClient])
  if (ids.length === 0) return <p className="hint">No approved entries yet. Drafts are never included.</p>
  return (
    <section aria-label="Built from">
      <h2>Built from these approved entries</h2>
      <Waiting result={entries.result}>
        {(views) => (
          <ul className="plain">
            {views.map(({ entry }) => (
              <li key={entry.id}>
                <Link to={`/entries/${entry.id}`}>{formatTime(entry.approved_at ?? entry.created_at)}</Link>
                {' · '}
                <UserLabel id={entry.author_id} />
              </li>
            ))}
          </ul>
        )}
      </Waiting>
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

  const client = useLoad(
    async () => (await api.getVisits()).map((v) => v.client).find((c) => c.id === clientId) ?? null,
    `client-${clientId}`,
  )
  const [fromEntries, setFromEntries] = useState('')
  const name =
    client.result.state === 'ready' && client.result.data
      ? clientName(client.result.data)
      : fromEntries

  return (
    <>
      <p>
        <Link to="/">← My visits</Link>
      </p>
      <h1>Handover{name && ` for ${name}`}</h1>
      {result.state === 'loading' && (
        <p className="hint">Building the handover from the approved entries. This can take up to a minute.</p>
      )}
      <Waiting result={result}>
        {(h) => (
          <>
            <p className="hint">Built {formatTime(h.created_at)}.</p>
            <Group title="What changed" items={h.changes} />
            <Group title="Still open" items={h.open_items} />
            <Group title="Watch" items={h.watch_items} />
            <Sources ids={h.entry_ids} onClient={setFromEntries} />
            <ErrorLine message={error} />
            {h.acknowledged_at ? (
              <p className="ack" role="status">
                Acknowledged by <UserLabel id={h.acknowledged_by} /> on {formatTime(h.acknowledged_at)}.
                You can start the visit.
              </p>
            ) : (
              <button className="primary" disabled={busy} onClick={() => void acknowledge(h)}>
                {busy ? 'Saving…' : 'I have read this handover'}
              </button>
            )}
          </>
        )}
      </Waiting>
    </>
  )
}
