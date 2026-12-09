export type EnvStatus = 'building' | 'ready' | 'failed'
export type RunStatus = 'running' | 'succeeded' | 'failed'

export type JsonSchema = Record<string, unknown>

export interface CapabilitySummary {
  id: string
  name: string
  description: string | null
  createdAt: string
  updatedAt: string
}

export interface CapabilityDetail extends CapabilitySummary {
  entrypoint: string
  inputs: JsonSchema
  readme: string | null
  envStatus: EnvStatus
  envError: string | null
}

export interface RunFile {
  name: string
  url: string
}

export interface Run {
  id: string
  capabilityId: string
  status: RunStatus
  createdAt: string
  exitCode: number | null
  output: string | null
  logs: string | null
  error: string | null
  files: RunFile[]
}

export interface Manifest {
  name: string
  entrypoint: string
  inputs: string
  description: string
}

export interface BundleFile {
  path: string
  file: File
}
