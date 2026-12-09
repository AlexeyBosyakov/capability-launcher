import type { BundleFile } from '../api/types'

const IGNORED_DIRS = new Set([
  '.venv',
  'venv',
  '__pycache__',
  '.git',
  'node_modules',
  '.mypy_cache',
  '.pytest_cache',
  '.ruff_cache',
  '.idea',
  '.vscode',
])
const IGNORED_FILES = new Set(['.DS_Store', 'Thumbs.db'])

export const MANIFEST_FILE = 'capability.yaml'

export interface PickedFolder {
  files: BundleFile[]
  skipped: number
}

export function readPickedFolder(fileList: FileList): PickedFolder {
  const all = Array.from(fileList).map((file) => ({
    file,
    segments: (file.webkitRelativePath || file.name).split('/'),
  }))

  const roots = new Set(all.map(({ segments }) => segments[0]))
  const stripRoot = roots.size === 1 && all.every(({ segments }) => segments.length > 1)

  const files: BundleFile[] = []
  for (const { file, segments } of all) {
    const relative = stripRoot ? segments.slice(1) : segments
    const ignored =
      relative.slice(0, -1).some((segment) => IGNORED_DIRS.has(segment)) ||
      IGNORED_FILES.has(relative[relative.length - 1])
    if (!ignored) files.push({ path: relative.join('/'), file })
  }
  files.sort((a, b) => a.path.localeCompare(b.path))
  return { files, skipped: all.length - files.length }
}

export function findRequiredFiles(files: BundleFile[], entrypoint: string): { path: string; present: boolean }[] {
  const paths = new Set(files.map((f) => f.path))
  const required = ['pyproject.toml', 'uv.lock']
  const entry = entrypoint.trim().replace(/^\.\//, '')
  if (entry) required.push(entry)
  return required.map((path) => ({ path, present: paths.has(path) }))
}

export function getTotalSize(files: BundleFile[]): number {
  return files.reduce((sum, { file }) => sum + file.size, 0)
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}
