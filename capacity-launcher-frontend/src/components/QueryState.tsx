import type { ReactNode } from 'react'

import { ApiError, getErrorMessages } from '../api/client'

export function QueryState({
  isPending,
  hasData,
  error,
  notFound = 'Not found.',
  children,
}: {
  isPending: boolean
  hasData: boolean
  error: unknown
  notFound?: string
  children: () => ReactNode
}) {
  if (error instanceof ApiError && error.isNotFound) return <p className="muted">{notFound}</p>
  if (error && !hasData) return <p className="alert alert-error">{getErrorMessages(error).join(' ')}</p>
  if (isPending) return <p className="muted">Loading…</p>
  return (
    <>
      {error ? <p className="note">Could not refresh: {getErrorMessages(error).join(' ')}</p> : null}
      {children()}
    </>
  )
}
