import { useState } from 'react'
import * as api from '../api/client'
import type { Entry } from '../api/client'
import { explain } from '../errors'
import { ErrorLine } from './Status'
import { useLoad } from './useLoad'

/** Draft the same dictation again with another model, to compare the two drafts in two tabs. */
export function Compare({
  visitId,
  entry,
  onCreated,
}: {
  visitId: string
  entry: Entry
  onCreated: (entryId: string) => void
}) {
  const models = useLoad(api.getModels, 'models')
  const [choice, setChoice] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const others =
    models.result.state === 'ready'
      ? models.result.data.models.filter((m) => m.available && m.name !== entry.model)
      : []
  const target = choice || others[0]?.name || ''

  if (!entry.transcript) return null
  if (others.length === 0)
    return <p className="hint">No other model is available to compare with.</p>

  async function run() {
    setBusy(true)
    setError(null)
    try {
      const view = await api.dictateText(visitId, entry.transcript, entry.transcript_language, target)
      onCreated(view.entry.id)
    } catch (e) {
      setError(explain(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="compare">
      <label>
        Compare with model
        <select value={target} onChange={(e) => setChoice(e.target.value)} disabled={busy}>
          {others.map((m) => (
            <option key={m.name}>{m.name}</option>
          ))}
        </select>
      </label>
      <button disabled={busy} onClick={() => void run()}>
        {busy ? 'Drafting…' : 'Compare models'}
      </button>
      {busy && <p role="status">A second draft takes about a minute, sometimes a few. Stay on this page.</p>}
      <ErrorLine message={error} />
    </div>
  )
}
