import { ApiError } from '../api/client'

export async function runWithForceRetry<T>(action: (force: boolean) => Promise<T>, confirmMessage: string): Promise<T | null> {
  try {
    return await action(false)
  } catch (error) {
    if (!(error instanceof ApiError) || !error.isConflict) throw error
    if (!window.confirm(`${error.message}\n\n${confirmMessage}`)) return null
    return action(true)
  }
}
