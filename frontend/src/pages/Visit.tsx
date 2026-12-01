import { Link, useParams } from 'react-router'
import * as api from '../api/client'
import type { Entry, Finding } from '../api/client'
import { Compare } from '../components/Compare'
import { Dictate } from '../components/Dictate'
import { Waiting } from '../components/Status'
import { useLoad } from '../components/useLoad'
import { clientName, findingTitle, formatDate, formatTime, payloadText } from '../format'

function FindingItem({ f }: { f: Finding }) {
  const reviewed = f.review.status === 'reviewed'
  return (
    <li>
      <strong>{findingTitle(f)}</strong>{' '}
      <span className={`badge ${reviewed ? 'approved' : 'preliminary'}`}>
        {reviewed ? 'reviewed' : 'not yet reviewed'}
      </span>
      <div className="hint">
        {formatDate(f.period.start)}
        {f.period.end !== f.period.start && ` to ${formatDate(f.period.end)}`}, confidence{' '}
        {f.confidence}
      </div>
      <div>{payloadText(f.payload)}</div>
    </li>
  )
}

function RecentEntry({ e }: { e: Entry }) {
  return (
    <article className="card">
      <div className="hint">{formatTime(e.approved_at ?? e.created_at)}</div>
      {e.sentences.map((s, i) => (
        <p key={i}>
          <span className="hint">{s.section}: </span>
          {s.text}
        </p>
      ))}
    </article>
  )
}

export default function Visit() {
  const { visitId = '' } = useParams()
  const context = useLoad(() => api.getContext(visitId), `context-${visitId}`)
  const entries = useLoad(() => api.listEntries(visitId), `entries-${visitId}`)

  return (
    <>
      <p>
        <Link to="/">← My visits</Link>
      </p>
      <Waiting result={context.result}>
        {(c) => (
          <>
            <h1>{clientName(c.client)}</h1>
            <p className="hint">
              Born {formatDate(c.client.birth_date)} · visit {formatTime(c.visit.started_at)}
            </p>

            <div className="start-here">
              Before you start this visit:{' '}
              <Link to={`/clients/${c.client.id}/handover`}>read the handover for {clientName(c.client)}</Link>
            </div>

            <section aria-labelledby="entries-h">
              <h2 id="entries-h">Entries for this visit</h2>
              <Waiting result={entries.result}>
                {(list) =>
                  list.length === 0 ? (
                    <p>No entry yet.</p>
                  ) : (
                    <>
                    {list.filter((e) => e.status !== 'discarded').length > 1 && (
                      <p className="notice">
                        There are several drafts of this visit. Open each one in its own tab with
                        "open in a new tab" and place the tabs side by side to compare them.
                      </p>
                    )}
                    <ul className="plain">
                      {list.map((e) => (
                        <li key={e.id}>
                          <Link to={`/entries/${e.id}`}>
                            {formatTime(e.created_at)} <span className={`badge ${e.status}`}>{e.status}</span>
                          </Link>{' '}
                          <span className="hint">model {e.model}</span>
                          {' · '}
                          <a href={`/entries/${e.id}`} target="_blank" rel="noreferrer">
                            open in a new tab
                          </a>
                          {e.status !== 'discarded' && (
                            <Compare visitId={visitId} entry={e} onCreated={entries.reload} />
                          )}
                        </li>
                      ))}
                    </ul>
                    </>
                  )
                }
              </Waiting>
            </section>

            <Dictate visitId={visitId} />

            <section aria-labelledby="findings-h">
              <h2 id="findings-h">Findings</h2>
              {c.findings.length === 0 ? (
                <p>No findings.</p>
              ) : (
                <ul className="plain">
                  {c.findings.map((f) => (
                    <FindingItem key={f.id} f={f} />
                  ))}
                </ul>
              )}
            </section>

            <section aria-labelledby="tasks-h">
              <h2 id="tasks-h">Open tasks</h2>
              {c.open_tasks.length === 0 ? (
                <p>No open tasks.</p>
              ) : (
                <ul className="plain">
                  {c.open_tasks.map((t) => (
                    <li key={t.id}>{t.description}</li>
                  ))}
                </ul>
              )}
            </section>

            <section aria-labelledby="recent-h">
              <h2 id="recent-h">Recent entries</h2>
              {c.recent_entries.length === 0 ? (
                <p>No earlier entries.</p>
              ) : (
                <>
                  {c.recent_entries.slice(0, 2).map((e) => (
                    <RecentEntry key={e.id} e={e} />
                  ))}
                  {c.recent_entries.length > 2 && (
                    <details>
                      <summary>Show {c.recent_entries.length - 2} older entries</summary>
                      {c.recent_entries.slice(2).map((e) => (
                        <RecentEntry key={e.id} e={e} />
                      ))}
                    </details>
                  )}
                </>
              )}
            </section>

          </>
        )}
      </Waiting>
    </>
  )
}
