import { useState } from 'react'
import { Link, useLocation, useParams } from 'react-router'
import * as api from '../api/client'
import type { EntryView, Rejected, Sentence, SourceView } from '../api/client'
import { useAuth } from '../auth'
import { explain } from '../errors'
import { ErrorLine, Waiting } from '../components/Status'
import { useLoad } from '../components/useLoad'
import { UserLabel } from '../components/UserLabel'
import { KIND_LABEL, clientName, formatTime, sectionOrder } from '../format'

type Line = { section: string; text: string }

function Sources({ sentence, sources }: { sentence: Sentence; sources: SourceView[] }) {
  return (
    <details className="sources">
      <summary>
        Sources ({sentence.sources.length})
        {sentence.preliminary && <span className="badge preliminary">preliminary</span>}
      </summary>
      <ul className="plain">
        {sentence.sources.map((ref) => {
          const found = sources.find((s) => s.kind === ref.kind && s.id === ref.id)
          return (
            <li key={`${ref.kind}-${ref.id}`}>
              <strong>{found?.label ?? KIND_LABEL[ref.kind]}</strong>
              {found?.text && <blockquote>{found.text}</blockquote>}
            </li>
          )
        })}
      </ul>
    </details>
  )
}

export default function Review() {
  const { entryId = '' } = useParams()
  const location = useLocation()
  const { user } = useAuth()
  const { result, set } = useLoad(() => api.getEntry(entryId), `entry-${entryId}`)
  const template = useLoad(api.getTemplate, 'template')
  const languages = useLoad(api.getLanguages, 'languages')

  const [editing, setEditing] = useState<Line[] | null>(null)
  const [confirm, setConfirm] = useState<'approve' | 'discard' | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const initial = (location.state as { rejected?: Rejected[] } | null)?.rejected ?? []
  const [rejected] = useState<Rejected[]>(initial)
  // A dictation that was spoken is shown open; a typed one is folded.
  const spoken = (location.state as { spoken?: boolean } | null)?.spoken === true

  async function act(make: () => Promise<EntryView>) {
    setBusy(true)
    setError(null)
    try {
      set(await make())
      setEditing(null)
      setConfirm(null)
    } catch (e) {
      setError(explain(e))
    } finally {
      setBusy(false)
    }
  }

  const langName = (code: string | null) =>
    (languages.result.state === 'ready' &&
      languages.result.data.languages.find((l) => l.code === code)?.name) ||
    code ||
    ''
  const sections = template.result.state === 'ready' ? template.result.data.sections : []

  return (
    <Waiting result={result}>
      {(view) => {
        const { entry } = view
        const mine = entry.author_id === user?.id
        const isDraft = entry.status === 'draft'
        const canAct = mine && isDraft
        const translated = entry.back_translation_language
        const incomplete = !!translated && entry.back_translation.length < entry.sentences.length
        const order = sectionOrder(entry.sentences, sections)
        const same = order.map((i) => ({ section: entry.sentences[i].section, text: entry.sentences[i].text }))
        let lastSection = ''

        return (
          <>
            <p>
              <Link to={`/visits/${entry.visit_id}`}>← Visit</Link>
            </p>
            <h1>
              Entry for {clientName(view.client)}{' '}
              <span className={`badge ${entry.status}`}>{entry.status}</span>
            </h1>
            <p className="hint">
              Written {formatTime(entry.created_at)}
              {entry.model && <> by model {entry.model}</>}
              {' · '}author <UserLabel id={entry.author_id} />
              {entry.approved_at && <> · approved {formatTime(entry.approved_at)}</>}
            </p>
            {!isDraft && (
              <p className="notice">
                {entry.status === 'approved'
                  ? 'This entry is in the record and cannot be changed.'
                  : 'This draft was discarded. It is not in the record.'}
              </p>
            )}

            {editing ? (
              <form
                className="stack"
                onSubmit={(e) => {
                  e.preventDefault()
                  void act(() => api.editEntry(entry.id, editing))
                }}
              >
                <h2>Edit</h2>
                {editing.map((line, i) => (
                  <fieldset key={i} className="line">
                    <label>
                      Section
                      <select
                        value={line.section}
                        onChange={(e) =>
                          setEditing(editing.map((l, j) => (j === i ? { ...l, section: e.target.value } : l)))
                        }
                      >
                        {[...new Set([...sections, line.section])].map((s) => (
                          <option key={s}>{s}</option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Sentence {i + 1}
                      <textarea
                        rows={2}
                        value={line.text}
                        onChange={(e) =>
                          setEditing(editing.map((l, j) => (j === i ? { ...l, text: e.target.value } : l)))
                        }
                      />
                    </label>
                    <button type="button" onClick={() => setEditing(editing.filter((_, j) => j !== i))}>
                      Remove sentence {i + 1}
                    </button>
                  </fieldset>
                ))}
                <button
                  type="button"
                  onClick={() => setEditing([...editing, { section: sections[0] ?? '', text: '' }])}
                >
                  Add a sentence
                </button>
                <p className="hint">Changed or new sentences are marked as written by you.</p>
                <div className="row">
                  <button className="primary" disabled={busy}>
                    {busy ? 'Saving…' : 'Save changes'}
                  </button>
                  <button type="button" onClick={() => setEditing(null)} disabled={busy}>
                    Cancel
                  </button>
                </div>
              </form>
            ) : (
              <>
              {entry.transcript && (
                <details className="transcript heard" open={spoken}>
                  <summary>What the system heard ({langName(entry.transcript_language)})</summary>
                  <blockquote lang={entry.transcript_language}>{entry.transcript}</blockquote>
                  <p className="hint">Check this against what you said before you trust the draft.</p>
                </details>
              )}
              <section aria-labelledby="draft-h">
                <h2 id="draft-h">{isDraft ? 'Draft' : 'Entry'}</h2>
                {entry.sentences.length === 0 && <p>The draft has no sentences.</p>}
                <ol className="pairs">
                  {order.map((i) => {
                    const s = entry.sentences[i]
                    const heading = s.section !== lastSection ? s.section : null
                    lastSection = s.section
                    return (
                      <li key={i}>
                        {heading && <h3>{heading}</h3>}
                        <div className="pair">
                          <div lang="de">
                            <div className="colhead">German</div>
                            <p>{s.text}</p>
                          </div>
                          {translated && (
                            <div lang={translated}>
                              <div className="colhead">{langName(translated)}</div>
                              <p>{entry.back_translation[i] ?? <em>missing</em>}</p>
                            </div>
                          )}
                        </div>
                        <Sources sentence={s} sources={view.sources} />
                      </li>
                    )
                  })}
                </ol>
              </section>
              </>
            )}

            {rejected.length > 0 && (
              <section aria-labelledby="removed-h" className="removed">
                <h2 id="removed-h">Removed sentences</h2>
                <p className="hint">The source check removed these. They are not part of the draft.</p>
                <ul className="plain">
                  {rejected.map((r, i) => (
                    <li key={i}>
                      <del>{r.text}</del>
                      <div className="hint">
                        {r.section}: {r.reason}
                      </div>
                    </li>
                  ))}
                </ul>
              </section>
            )}

            {incomplete && canAct && !editing && (
              <div role="alert" className="notice warn">
                <p>
                  The version in {langName(translated)} is incomplete, so this entry cannot be
                  approved yet.
                </p>
                <button disabled={busy} onClick={() => void act(() => api.editEntry(entry.id, same))}>
                  Save again
                </button>
              </div>
            )}

            <ErrorLine message={error} />

            {canAct && !editing && (
              <div className="actions">
                {confirm === null && (
                  <>
                    <button className="primary" disabled={busy || incomplete} onClick={() => setConfirm('approve')}>
                      Approve
                    </button>
                    <button
                      disabled={busy}
                      onClick={() => setEditing(same.length ? same : [{ section: sections[0] ?? '', text: '' }])}
                    >
                      Edit
                    </button>
                    <button className="danger" disabled={busy} onClick={() => setConfirm('discard')}>
                      Discard
                    </button>
                  </>
                )}
                {confirm === 'approve' && (
                  <>
                    <p>Approving adds this entry to the record under your name.</p>
                    <button className="primary" disabled={busy} onClick={() => void act(() => api.approveEntry(entry.id))}>
                      Yes, approve
                    </button>
                    <button disabled={busy} onClick={() => setConfirm(null)}>
                      Back
                    </button>
                  </>
                )}
                {confirm === 'discard' && (
                  <>
                    <p>Discarding throws this draft away. Nothing is added to the record.</p>
                    <button className="danger" disabled={busy} onClick={() => void act(() => api.discardEntry(entry.id))}>
                      Yes, discard
                    </button>
                    <button disabled={busy} onClick={() => setConfirm(null)}>
                      Back
                    </button>
                  </>
                )}
              </div>
            )}


            {entry.status === 'approved' && mine && (
              <p>
                <Link to={`/clients/${entry.client_id}/handover`}>Open the handover</Link>
              </p>
            )}
          </>
        )
      }}
    </Waiting>
  )
}
