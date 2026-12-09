import type { EnvStatus, RunStatus } from '../api/types'

const RUN_LABELS: Record<RunStatus, string> = {
  running: 'Running',
  succeeded: 'Succeeded',
  failed: 'Failed',
}

const ENV_LABELS: Record<EnvStatus, string> = {
  building: 'Building environment',
  ready: 'Environment ready',
  failed: 'Environment build failed',
}

export function RunStatusBadge({ status }: { status: RunStatus }) {
  return <span className={`badge badge-${status}`}>{RUN_LABELS[status]}</span>
}

export function EnvStatusBadge({ status }: { status: EnvStatus }) {
  return <span className={`badge badge-env-${status}`}>{ENV_LABELS[status]}</span>
}
