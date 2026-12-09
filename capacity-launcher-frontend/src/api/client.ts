const API_BASE_URL = (import.meta.env.VITE_API_URL ?? 'http://localhost:8000').replace(/\/+$/, '')

export function buildApiUrl(path: string): string {
  return `${API_BASE_URL}${path}`
}

export class ApiError extends Error {
  readonly status: number
  readonly code: string | undefined
  readonly errors: string[]

  constructor(status: number, message: string, code?: string, errors: string[] = []) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.errors = errors
  }

  get isConflict(): boolean {
    return this.status === 409
  }

  get isNotFound(): boolean {
    return this.status === 404
  }

  get messages(): string[] {
    return this.errors.length > 0 ? this.errors : [this.message]
  }
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(buildApiUrl(`/api/v1${path}`), init)
  if (response.status === 204) {
    return undefined as T
  }

  const body = await response.json().catch(() => null)
  if (!response.ok) {
    throw new ApiError(
      response.status,
      body?.detail ?? response.statusText,
      body?.code,
      Array.isArray(body?.errors) ? body.errors : [],
    )
  }
  return (body as { result: T }).result
}

export function buildJsonBody(data: unknown): RequestInit {
  return { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) }
}

export function getErrorMessages(error: unknown): string[] {
  if (error instanceof ApiError) return error.messages
  if (error instanceof Error) return [error.message]
  return [String(error)]
}
