import { Link } from 'react-router'

import { useCapabilities } from '../api/capabilities'
import { QueryState } from '../components/QueryState'
import { formatDate } from '../lib/output'

export function CatalogPage() {
  const { data: capabilities, isPending, error } = useCapabilities()

  return (
    <>
      <h1>Capabilities</h1>
      <QueryState isPending={isPending} hasData={capabilities !== undefined} error={error}>
        {() =>
          capabilities!.length === 0 ? (
            <p className="muted">
              Nothing published yet. <Link to="/capabilities/new">Publish the first capability</Link>.
            </p>
          ) : (
            <ul className="cards">
              {capabilities!.map((capability) => (
                <li key={capability.id}>
                  <Link to={`/capabilities/${capability.id}`} className="card">
                    <span className="card-title">{capability.name}</span>
                    {capability.description && <span className="card-text">{capability.description}</span>}
                    <span className="muted small">Updated {formatDate(capability.updatedAt)}</span>
                  </Link>
                </li>
              ))}
            </ul>
          )
        }
      </QueryState>
    </>
  )
}
