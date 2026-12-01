import { Link } from 'react-router'
import * as api from '../api/client'
import type { VisitItem } from '../api/client'
import { Waiting } from '../components/Status'
import { useLoad } from '../components/useLoad'
import { clientName, formatTime } from '../format'

export type Group = { title: string; items: VisitItem[]; collapsed?: boolean }

const sameDay = (a: Date, b: Date) => a.toDateString() === b.toDateString()
const isDone = (v: VisitItem) => v.entries.some((e) => e.status === 'approved')
const hasDraft = (v: VisitItem) => v.entries.some((e) => e.status === 'draft')
const time = (v: VisitItem) => new Date(v.visit.started_at).getTime()

/**
 * Each visit appears once. Drafts waiting for approval come first, then today's
 * unfinished visits, today's finished ones, upcoming ones and earlier ones.
 */
export function groupVisits(items: VisitItem[], now = new Date()): Group[] {
  const waiting = items.filter(hasDraft)
  const rest = items.filter((v) => !hasDraft(v))
  const today = rest.filter((v) => sameDay(new Date(v.visit.started_at), now))
  const later = rest.filter((v) => !today.includes(v) && time(v) > now.getTime())
  const earlier = rest.filter((v) => !today.includes(v) && !later.includes(v))
  const asc = (a: VisitItem, b: VisitItem) => time(a) - time(b)
  const desc = (a: VisitItem, b: VisitItem) => time(b) - time(a)
  return [
    { title: 'Drafts waiting for your approval', items: [...waiting].sort(asc) },
    { title: 'Today, still to do', items: today.filter((v) => !isDone(v)).sort(asc) },
    { title: 'Today, done', items: today.filter(isDone).sort(asc) },
    { title: 'Upcoming', items: [...later].sort(asc) },
    { title: 'Earlier, without an approved entry', items: earlier.filter((v) => !isDone(v)).sort(desc) },
    { title: 'Earlier, done', items: earlier.filter(isDone).sort(desc), collapsed: true },
  ].filter((g) => g.items.length > 0)
}

function Card({ item }: { item: VisitItem }) {
  const { visit, client, entries } = item
  return (
    <li>
      <Link to={`/visits/${visit.id}`}>
        <strong>{clientName(client)}</strong>
        <span className="hint">{formatTime(visit.started_at)}</span>
        <span>
          {entries.length === 0 && <span className="badge">No entry yet</span>}
          {entries.map((e) => (
            <span key={e.id} className={`badge ${e.status}`}>
              {e.status}
            </span>
          ))}
        </span>
      </Link>
    </li>
  )
}

export default function Visits() {
  const { result } = useLoad(api.getVisits, 'visits')
  return (
    <>
      <h1>My visits</h1>
      <Waiting result={result}>
        {(items) => {
          const groups = groupVisits(items)
          if (groups.length === 0) return <p>No visits.</p>
          return groups.map((g) =>
            g.collapsed ? (
              <details key={g.title}>
                <summary>
                  <h2 className="group inline">
                    {g.title} ({g.items.length})
                  </h2>
                </summary>
                <ul className="cards">
                  {g.items.map((i) => (
                    <Card key={i.visit.id} item={i} />
                  ))}
                </ul>
              </details>
            ) : (
              <section key={g.title} aria-label={g.title}>
                <h2 className="group">
                  {g.title} ({g.items.length})
                </h2>
                <ul className="cards">
                  {g.items.map((i) => (
                    <Card key={i.visit.id} item={i} />
                  ))}
                </ul>
              </section>
            ),
          )
        }}
      </Waiting>
    </>
  )
}
