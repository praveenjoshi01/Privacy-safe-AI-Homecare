import * as api from '../api/client'
import { Waiting } from '../components/Status'
import { useLoad } from '../components/useLoad'
import { formatTime } from '../format'

export default function Audit() {
  const { result } = useLoad(api.getAudit, 'audit')
  return (
    <>
      <h1>Audit log</h1>
      <Waiting result={result}>
        {(records) => (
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
                {[...records].reverse().map((r, i) => (
                  <tr key={i}>
                    <td>{formatTime(r.when)}</td>
                    <td>{r.who}</td>
                    <td>{r.action}</td>
                    <td>{r.what}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Waiting>
    </>
  )
}
