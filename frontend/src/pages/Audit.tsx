import { useState } from 'react'
import * as api from '../api/client'
import { Waiting } from '../components/Status'
import { UserLabel } from '../components/UserLabel'
import { useLoad } from '../components/useLoad'
import { formatTime } from '../format'

export default function Audit() {
  const { result, reload } = useLoad(api.getAudit, 'audit')
  const [action, setAction] = useState('')
  return (
    <>
      <h1>Audit log</h1>
      <Waiting result={result}>
        {(records) => {
          const actions = [...new Set(records.map((r) => r.action))].sort()
          const shown = [...records].reverse().filter((r) => !action || r.action === action)
          return (
            <>
              <div className="filters">
                <label>
                  Action
                  <select value={action} onChange={(e) => setAction(e.target.value)}>
                    <option value="">All actions</option>
                    {actions.map((a) => (
                      <option key={a}>{a}</option>
                    ))}
                  </select>
                </label>
                <button onClick={reload}>Refresh</button>
              </div>
              <p className="hint">
                {shown.length} of {records.length} records, newest first.
              </p>
              <div className="scroll">
                <table>
                  <thead>
                    <tr>
                      <th>When</th>
                      <th>Who</th>
                      <th>Action</th>
                      <th>What</th>
                    </tr>
                  </thead>
                  <tbody>
                    {shown.map((r, i) => (
                      <tr key={i}>
                        <td>{formatTime(r.when)}</td>
                        <td>
                          <UserLabel id={r.who} />
                        </td>
                        <td>{r.action}</td>
                        <td>{r.what}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )
        }}
      </Waiting>
    </>
  )
}
