import { Link } from 'react-router'

import { getErrorMessages } from '../api/client'
import { useRuns } from '../api/runs'
import { formatDate } from '../lib/output'
import { RunStatusBadge } from './StatusBadge'

export function RunHistory({ capabilityId }: { capabilityId: string }) {
  const { data: runs, error } = useRuns(capabilityId)

  if (!runs) {
    return error ? <p className="alert alert-error">{getErrorMessages(error).join(' ')}</p> : <p className="muted">Loading…</p>
  }
  if (runs.length === 0) return <p className="muted">No runs yet.</p>

  return (
    <table className="table">
      <thead>
        <tr>
          <th>Started</th>
          <th>Status</th>
          <th>Exit code</th>
          <th>Files</th>
        </tr>
      </thead>
      <tbody>
        {runs.map((run) => (
          <tr key={run.id}>
            <td>
              <Link to={`/capabilities/${capabilityId}/runs/${run.id}`}>{formatDate(run.createdAt)}</Link>
            </td>
            <td>
              <RunStatusBadge status={run.status} />
            </td>
            <td>{run.exitCode ?? '—'}</td>
            <td>{run.files.length || '—'}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
