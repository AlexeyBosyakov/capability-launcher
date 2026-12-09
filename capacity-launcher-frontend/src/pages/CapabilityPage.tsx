import { useState } from 'react'
import Markdown from 'react-markdown'
import { Link, useNavigate, useParams } from 'react-router'

import { useCapability, useDeleteCapability } from '../api/capabilities'
import { getErrorMessages } from '../api/client'
import { useStartRun } from '../api/runs'
import type { CapabilityDetail } from '../api/types'
import { CapabilityForm } from '../components/CapabilityForm'
import { ErrorBoundary } from '../components/ErrorBoundary'
import { ErrorList } from '../components/ErrorList'
import { QueryState } from '../components/QueryState'
import { RunHistory } from '../components/RunHistory'
import { EnvStatusBadge } from '../components/StatusBadge'
import { runWithForceRetry } from '../lib/force'

export function CapabilityPage() {
  const { capabilityId = '' } = useParams()
  const { data, isPending, error } = useCapability(capabilityId)

  return (
    <QueryState isPending={isPending} hasData={data !== undefined} error={error} notFound="This capability does not exist (it may have been deleted).">
      {() => <CapabilityView key={data!.id} capability={data!} />}
    </QueryState>
  )
}

function CapabilityView({ capability }: { capability: CapabilityDetail }) {
  const navigate = useNavigate()
  const [formData, setFormData] = useState<Record<string, unknown>>({})
  const startRun = useStartRun(capability.id)
  const ready = capability.envStatus === 'ready'
  const deleteCapability = useDeleteCapability()
  const [deleteErrors, setDeleteErrors] = useState<string[]>([])

  const run = (params: Record<string, unknown>) =>
    startRun.mutate(params, {
      onSuccess: (created) => navigate(`/capabilities/${capability.id}/runs/${created.id}`),
    })

  const remove = async () => {
    if (!window.confirm(`Delete "${capability.name}" together with all its runs?`)) return
    setDeleteErrors([])
    try {
      const done = await runWithForceRetry(
        (force) => deleteCapability.mutateAsync({ id: capability.id, force }).then(() => true),
        'Cancel the running runs and delete anyway?',
      )
      if (done) navigate('/')
    } catch (error) {
      setDeleteErrors(getErrorMessages(error))
    }
  }

  return (
    <div className="stack">
      <div className="page-header">
        <div>
          <h1>{capability.name}</h1>
          {capability.description && <p className="lead">{capability.description}</p>}
          <div className="meta">
            <EnvStatusBadge status={capability.envStatus} />
            <span className="muted small">
              Entrypoint <code>{capability.entrypoint}</code>
            </span>
          </div>
        </div>
        <div className="actions">
          <Link to={`/capabilities/${capability.id}/edit`} className="button">
            Edit
          </Link>
          <button className="button danger" onClick={remove} disabled={deleteCapability.isPending}>
            {deleteCapability.isPending ? 'Deleting…' : 'Delete'}
          </button>
        </div>
      </div>

      <ErrorList title="Could not delete" messages={deleteErrors} />

      {capability.envStatus === 'failed' && (
        <details className="alert alert-error">
          <summary>The environment build failed. Fix the dependencies and republish the capability to retry.</summary>
          {capability.envError && <pre className="plain">{capability.envError}</pre>}
        </details>
      )}

      <div className="columns">
        <section className="panel">
          <h2>Run</h2>
          {capability.envStatus === 'building' && (
            <p className="muted">The environment is being built. You can run the capability once it is ready.</p>
          )}
          <ErrorList title="Could not start the run" messages={startRun.error ? getErrorMessages(startRun.error) : []} />
          <ErrorBoundary
            resetKey={capability.updatedAt}
            fallback={(error) => (
              <p className="field-error">
                The inputs schema cannot be rendered as a form: {error.message}. Fix it and republish the capability.
              </p>
            )}
          >
            <CapabilityForm
              inputs={capability.inputs}
              formData={formData}
              onChange={setFormData}
              onSubmit={run}
              disabled={startRun.isPending || !ready}
            >
              <button type="submit" className="button primary" disabled={startRun.isPending || !ready}>
                {startRun.isPending ? 'Starting…' : 'Run'}
              </button>
            </CapabilityForm>
          </ErrorBoundary>
        </section>

        <section className="panel">
          <h2>About</h2>
          {capability.readme ? (
            <div className="markdown">
              <Markdown>{capability.readme}</Markdown>
            </div>
          ) : (
            <p className="muted">No README.</p>
          )}
        </section>
      </div>

      <section>
        <h2>Run history</h2>
        <RunHistory capabilityId={capability.id} />
      </section>
    </div>
  )
}
