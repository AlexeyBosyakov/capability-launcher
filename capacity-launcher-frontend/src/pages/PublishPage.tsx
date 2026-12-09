import { load as loadYaml } from 'js-yaml'
import { useMemo, useState, type ChangeEvent, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router'

import { useCapability, useSaveCapability } from '../api/capabilities'
import { getErrorMessages } from '../api/client'
import type { CapabilityDetail } from '../api/types'
import { CapabilityForm } from '../components/CapabilityForm'
import { ErrorBoundary } from '../components/ErrorBoundary'
import { ErrorList } from '../components/ErrorList'
import { QueryState } from '../components/QueryState'
import {
  MANIFEST_FILE,
  formatBytes,
  readPickedFolder,
  findRequiredFiles,
  getTotalSize,
  type PickedFolder,
} from '../lib/folderFiles'
import { runWithForceRetry } from '../lib/force'
import { parseInputsSchema } from '../lib/uiSchema'

const MAX_FILES = 200
const MAX_TOTAL_BYTES = 20 * 1024 * 1024

const EMPTY_INPUTS = JSON.stringify({ type: 'object', properties: {} }, null, 2)

const INPUTS_PLACEHOLDER = JSON.stringify(
  {
    type: 'object',
    required: ['text'],
    properties: {
      text: { type: 'string', title: 'Text', format: 'textarea' },
      mode: { type: 'string', title: 'Mode', enum: ['fast', 'accurate'], default: 'fast' },
      limit: { type: 'integer', title: 'Limit', minimum: 1, maximum: 100 },
      verbose: { type: 'boolean', title: 'Verbose', default: false },
      file: { type: 'string', title: 'File', format: 'data-url' },
    },
  },
  null,
  2,
)

export function PublishPage() {
  const { capabilityId } = useParams()
  const { data, isPending, error } = useCapability(capabilityId ?? '', { enabled: capabilityId !== undefined })

  if (capabilityId === undefined) return <PublishForm />
  return (
    <QueryState isPending={isPending} hasData={data !== undefined} error={error} notFound="This capability does not exist.">
      {() => <PublishForm key={data!.id} existing={data!} />}
    </QueryState>
  )
}

function PublishForm({ existing }: { existing?: CapabilityDetail }) {
  const navigate = useNavigate()
  const save = useSaveCapability()

  const [name, setName] = useState(existing?.name ?? '')
  const [description, setDescription] = useState(existing?.description ?? '')
  const [entrypoint, setEntrypoint] = useState(existing?.entrypoint ?? 'main.py')
  const [inputsText, setInputsText] = useState(existing ? JSON.stringify(existing.inputs, null, 2) : '')
  const [folder, setFolder] = useState<PickedFolder | null>(null)
  const [manifestNote, setManifestNote] = useState<string | null>(null)
  const [errors, setErrors] = useState<string[]>([])

  const effectiveInputsText = inputsText.trim() === '' ? EMPTY_INPUTS : inputsText
  const parsedInputs = useMemo(() => parseInputsSchema(effectiveInputsText), [effectiveInputsText])
  const required = folder ? findRequiredFiles(folder.files, entrypoint) : []
  const size = folder ? getTotalSize(folder.files) : 0

  const pickFolder = async (event: ChangeEvent<HTMLInputElement>) => {
    if (!event.target.files || event.target.files.length === 0) return
    const picked = readPickedFolder(event.target.files)
    setFolder(picked)
    setManifestNote(null)

    const manifestFile = picked.files.find((f) => f.path === MANIFEST_FILE)
    if (!manifestFile) return
    try {
      const manifest = loadYaml(await manifestFile.file.text())
      if (typeof manifest !== 'object' || manifest === null) throw new Error('not a mapping')
      const m = manifest as Record<string, unknown>
      if (typeof m.name === 'string') setName(m.name)
      if (typeof m.description === 'string') setDescription(m.description)
      if (typeof m.entrypoint === 'string') setEntrypoint(m.entrypoint)
      if (typeof m.inputs === 'object' && m.inputs !== null) setInputsText(JSON.stringify(m.inputs, null, 2))
      setManifestNote(`Fields filled in from ${MANIFEST_FILE}. What you submit below is what gets published.`)
    } catch (e) {
      setManifestNote(`Could not read ${MANIFEST_FILE}: ${(e as Error).message}`)
    }
  }

  const validate = (): string[] => {
    const problems: string[] = []
    if (!name.trim()) problems.push('Name is required.')
    if (!entrypoint.trim()) problems.push('Entrypoint is required.')
    if ('error' in parsedInputs) problems.push(`Inputs: ${parsedInputs.error}`)
    if (!folder || folder.files.length === 0) {
      problems.push(existing ? 'Choose the folder with the new files (they replace the current ones).' : 'Choose the capability folder.')
    } else {
      for (const file of required) if (!file.present) problems.push(`Missing required file: ${file.path}`)
      if (folder.files.length > MAX_FILES) problems.push(`Too many files: ${folder.files.length} (max ${MAX_FILES}).`)
      if (size > MAX_TOTAL_BYTES) problems.push(`Files too large: ${formatBytes(size)} (max ${formatBytes(MAX_TOTAL_BYTES)}).`)
    }
    return problems
  }

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    const problems = validate()
    setErrors(problems)
    if (problems.length > 0 || !folder) return

    const manifest = { name: name.trim(), entrypoint: entrypoint.trim(), inputs: effectiveInputsText, description }
    try {
      const saved = await runWithForceRetry(
        (force) => save.mutateAsync({ id: existing?.id, manifest, files: folder.files, force }),
        'Cancel the running runs and update anyway?',
      )
      if (saved) navigate(`/capabilities/${saved.id}`)
    } catch (error) {
      setErrors(getErrorMessages(error))
    }
  }

  return (
    <form className="stack" onSubmit={submit} noValidate>
      {existing && (
        <Link to={`/capabilities/${existing.id}`} className="back">
          ← {existing.name}
        </Link>
      )}
      <h1>{existing ? `Update ${existing.name}` : 'Publish a capability'}</h1>

      <ErrorList title={existing ? 'Could not update' : 'Could not publish'} messages={errors} />

      <section className="panel">
        <h2>Files</h2>
        <p className="muted">
          Pick the capability folder. It must contain <code>pyproject.toml</code>, <code>uv.lock</code> and the
          entrypoint. {existing && 'The new files replace all current ones.'}
        </p>
        <input
          type="file"
          multiple
          ref={(el) => el?.setAttribute('webkitdirectory', '')}
          onChange={pickFolder}
        />
        {folder && (
          <div className="folder-summary">
            <ul className="checklist">
              {required.map((file) => (
                <li key={file.path} className={file.present ? 'ok' : 'missing'}>
                  {file.present ? '✓' : '✗'} <code>{file.path}</code>
                </li>
              ))}
            </ul>
            <p className="muted small">
              {folder.files.length} files, {formatBytes(size)}
              {folder.skipped > 0 && ` (${folder.skipped} skipped from .venv, __pycache__, .git, …)`}
            </p>
            <details>
              <summary>Show files</summary>
              <ul className="file-list">
                {folder.files.map((f) => (
                  <li key={f.path}>
                    <code>{f.path}</code>
                  </li>
                ))}
              </ul>
            </details>
          </div>
        )}
        {manifestNote && <p className="note">{manifestNote}</p>}
      </section>

      <section className="panel">
        <h2>Manifest</h2>
        <div className="fields">
          <label>
            Name
            <input value={name} onChange={(e) => setName(e.target.value)} required />
          </label>
          <label>
            Entrypoint
            <input value={entrypoint} onChange={(e) => setEntrypoint(e.target.value)} placeholder="main.py" required />
          </label>
          <label className="wide">
            Description
            <input value={description} onChange={(e) => setDescription(e.target.value)} />
          </label>
        </div>
      </section>

      <div className="columns">
        <section className="panel">
          <h2>Inputs (JSON Schema)</h2>
          <textarea
            className="code"
            value={inputsText}
            onChange={(e) => setInputsText(e.target.value)}
            placeholder={INPUTS_PLACEHOLDER}
            spellCheck={false}
            rows={22}
          />
          {'error' in parsedInputs && <p className="field-error">{parsedInputs.error}</p>}
        </section>
        <section className="panel">
          <h2>Form preview</h2>
          {'schema' in parsedInputs ? (
            <ErrorBoundary
              resetKey={inputsText}
              fallback={(error) => <p className="field-error">Cannot render this schema: {error.message}</p>}
            >
              <CapabilityForm inputs={parsedInputs.schema} preview />
            </ErrorBoundary>
          ) : (
            <p className="muted">Fix the JSON to see the form.</p>
          )}
        </section>
      </div>

      <div className="actions">
        <button type="submit" className="button primary" disabled={save.isPending}>
          {save.isPending ? 'Uploading…' : existing ? 'Update capability' : 'Publish capability'}
        </button>
        <Link to={existing ? `/capabilities/${existing.id}` : '/'} className="button">
          Cancel
        </Link>
      </div>
    </form>
  )
}
