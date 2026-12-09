import { Link, useRouteError } from 'react-router'

import { getErrorMessages } from '../api/client'

export function RouteError() {
  const error = useRouteError()

  return (
    <div className="stack">
      <h1>Something went wrong</h1>
      <p className="alert alert-error">{getErrorMessages(error).join(' ')}</p>
      <p>
        <Link to="/">Back to the capabilities</Link>
      </p>
    </div>
  )
}
