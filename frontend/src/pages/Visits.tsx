import { Link } from 'react-router'
import * as api from '../api/client'
import { Waiting } from '../components/Status'
import { useLoad } from '../components/useLoad'
import { clientName, formatTime } from '../format'

export default function Visits() {
  const { result } = useLoad(api.getVisits, 'visits')
  return (
    <>
      <h1>My visits</h1>
      <Waiting result={result}>
        {(items) =>
          items.length === 0 ? (
            <p>No visits today.</p>
          ) : (
            <ul className="cards">
              {items.map(({ visit, client, entries }) => (
                <li key={visit.id}>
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
              ))}
            </ul>
          )
        }
      </Waiting>
    </>
  )
}
