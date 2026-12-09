import { buildApiUrl } from '../api/client'
import type { Run } from '../api/types'
import { isImage, formatOutput } from '../lib/output'

export function RunResult({ run }: { run: Run }) {
  const output = run.output ? formatOutput(run.output) : null

  return (
    <div className="stack">
      {run.error && (
        <div className="alert alert-error">
          <strong>Error</strong>
          <pre className="plain">{run.error}</pre>
        </div>
      )}

      <section>
        <h3>Output {output?.isJson && <span className="muted small">(JSON)</span>}</h3>
        {output && output.text.length > 0 ? <pre>{output.text}</pre> : <p className="muted">No output.</p>}
      </section>

      {run.files.length > 0 && (
        <section>
          <h3>Files</h3>
          <ul className="files">
            {run.files.map((file) => (
              <li key={file.name}>
                <a href={buildApiUrl(file.url)} target="_blank" rel="noreferrer">
                  {file.name}
                </a>
                {isImage(file.name) && <img src={buildApiUrl(file.url)} alt={file.name} className="preview" />}
              </li>
            ))}
          </ul>
        </section>
      )}

      <section>
        <details open={run.status === 'failed'}>
          <summary>
            <h3 className="inline">Logs</h3>
          </summary>
          {run.logs ? <pre>{run.logs}</pre> : <p className="muted">No logs.</p>}
        </details>
      </section>
    </div>
  )
}
