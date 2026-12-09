import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'

import { useCapability } from '../api/capabilities'
import { runKeys, useRun } from '../api/runs'
import { QueryState } from '../components/QueryState'
import { RunResult } from '../components/RunResult'
import { RunStatusBadge } from '../components/StatusBadge'
import { formatDate } from '../lib/output'

export function RunPage() {
  const { capabilityId = '', runId = '' } = useParams()
  const queryClient = useQueryClient()
  const { data: run, isPending, error } = useRun(capabilityId, runId)
  const running = run?.status === 'running'
  const { data: capability } = useCapability(capabilityId)
  const [copied, setCopied] = useState(false)

  const status = run?.status
  useEffect(() => {
    if (status === undefined || status === 'running') return
    void queryClient.invalidateQueries({ queryKey: runKeys.list(capabilityId), exact: true })
  }, [status, capabilityId, queryClient])

  const copyLink = async () => {
    await navigator.clipboard.writeText(window.location.href)
    setCopied(true)
    window.setTimeout(() => setCopied(false), 1500)
  }

  return (
    <QueryState isPending={isPending} hasData={run !== undefined} error={error} notFound="This run does not exist.">
      {() => (
        <div className="stack">
          <Link to={`/capabilities/${capabilityId}`} className="back">
            ← {capability?.name ?? 'Capability'}
          </Link>

          <div className="page-header">
            <div>
              <h1>Run</h1>
              <div className="meta">
                <RunStatusBadge status={run!.status} />
                <span className="muted small">Started {formatDate(run!.createdAt)}</span>
                {run!.exitCode !== null && <span className="muted small">Exit code {run!.exitCode}</span>}
              </div>
            </div>
            <div className="actions">
              <button className="button" onClick={copyLink}>
                {copied ? 'Copied' : 'Copy link'}
              </button>
            </div>
          </div>

          {running ? (
            <div className="panel running">
              <span className="spinner" aria-hidden />
              <div>
                <strong>Running…</strong>
                <p className="muted">Output, logs and files appear when the run finishes.</p>
              </div>
            </div>
          ) : (
            <RunResult run={run!} />
          )}
        </div>
      )}
    </QueryState>
  )
}
