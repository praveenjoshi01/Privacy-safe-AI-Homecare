import { useState } from 'react'
import { useNavigate } from 'react-router'
import * as api from '../api/client'
import type { EntryView } from '../api/client'
import { useAuth } from '../auth'
import { ErrorLine } from './Status'
import { Recorder } from './Recorder'
import { useLoad } from './useLoad'

export function Dictate({ visitId }: { visitId: string }) {
  const { user } = useAuth()
  const navigate = useNavigate()
  const languages = useLoad(api.getLanguages, 'languages')
  const models = useLoad(api.getModels, 'models')
  const [mode, setMode] = useState<'type' | 'record'>('type')
  const [text, setText] = useState('')
  const [language, setLanguage] = useState(user?.language ?? 'de')
  const [model, setModel] = useState<string>('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const modelList = models.result.state === 'ready' ? models.result.data : null
  const chosen = model || modelList?.default || ''

  async function run(make: () => Promise<EntryView>) {
    setBusy(true)
    setError(null)
    try {
      const view = await make()
      navigate(`/entries/${view.entry.id}`, { state: { rejected: view.rejected } })
    } catch (e) {
      setError((e as Error).message)
      setBusy(false)
    }
  }

  return (
    <section aria-labelledby="dictate-h" className="stack">
      <h2 id="dictate-h">Dictate</h2>
      <div className="row">
        <label>
          Spoken language
          <select value={language} onChange={(e) => setLanguage(e.target.value)}>
            {(languages.result.state === 'ready' ? languages.result.data.languages : []).map(
              (l) => (
                <option key={l.code} value={l.code}>
                  {l.name}
                </option>
              ),
            )}
          </select>
        </label>
        <label>
          Model
          <select value={chosen} onChange={(e) => setModel(e.target.value)}>
            {(modelList?.models ?? []).map((m) => (
              <option key={m.name} value={m.name} disabled={!m.available}>
                {m.name}
                {m.available ? '' : ' (not available)'}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="tabs" role="group" aria-label="How to dictate">
        <button type="button" aria-pressed={mode === 'type'} onClick={() => setMode('type')}>
          Type
        </button>
        <button type="button" aria-pressed={mode === 'record'} onClick={() => setMode('record')}>
          Record audio
        </button>
      </div>
      {mode === 'type' ? (
        <form
          className="stack"
          onSubmit={(e) => {
            e.preventDefault()
            void run(() => api.dictateText(visitId, text, language, chosen || undefined))
          }}
        >
          <label>
            What happened during the visit?
            <textarea rows={6} value={text} onChange={(e) => setText(e.target.value)} />
          </label>
          <button className="primary" disabled={busy || !text.trim()}>
            {busy ? 'Writing the draft…' : 'Create draft'}
          </button>
        </form>
      ) : (
        <Recorder
          disabled={busy}
          onSubmit={(blob) =>
            void run(() => api.dictateAudio(visitId, blob, language, chosen || undefined))
          }
        />
      )}
      {busy && <p role="status">This can take a minute with a real model.</p>}
      <ErrorLine message={error} />
      <p className="hint">Audio is used once for the draft and is not stored.</p>
    </section>
  )
}
