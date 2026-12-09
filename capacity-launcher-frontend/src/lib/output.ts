export function formatOutput(output: string): { text: string; isJson: boolean } {
  const trimmed = output.trim()
  if (trimmed.startsWith('{') || trimmed.startsWith('[')) {
    try {
      return { text: JSON.stringify(JSON.parse(trimmed), null, 2), isJson: true }
    } catch {
      return { text: output, isJson: false }
    }
  }
  return { text: output, isJson: false }
}

const IMAGE_EXTENSIONS = ['.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp']

export function isImage(name: string): boolean {
  const lower = name.toLowerCase()
  return IMAGE_EXTENSIONS.some((extension) => lower.endsWith(extension))
}

export function formatDate(value: string): string {
  return new Date(value).toLocaleString()
}
