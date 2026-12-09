import type { UiSchema } from '@rjsf/utils'
import { customizeValidator } from '@rjsf/validator-ajv8'

import type { JsonSchema } from '../api/types'

export const validator = customizeValidator({ customFormats: { textarea: () => true } })

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

export function buildUiSchema(schema: JsonSchema): UiSchema {
  const uiSchema: UiSchema = {}
  const properties = schema.properties
  if (!isObject(properties)) return uiSchema

  for (const [name, property] of Object.entries(properties)) {
    if (!isObject(property)) continue
    if (property.type === 'string' && property.format === 'textarea') {
      uiSchema[name] = { 'ui:widget': 'textarea', 'ui:options': { rows: 6 } }
    } else if (property.type === 'object') {
      const nested = buildUiSchema(property)
      if (Object.keys(nested).length > 0) uiSchema[name] = nested
    }
  }
  return uiSchema
}

export function parseInputsSchema(text: string): { schema: JsonSchema } | { error: string } {
  let parsed: unknown
  try {
    parsed = JSON.parse(text)
  } catch (e) {
    return { error: `Invalid JSON: ${(e as Error).message}` }
  }
  if (!isObject(parsed)) return { error: 'Inputs must be a JSON object (a JSON Schema).' }
  const properties = isObject(parsed.properties) ? parsed.properties : {}
  const required = Array.isArray(parsed.required) ? parsed.required : []
  const missing = required.filter((name) => typeof name !== 'string' || !(name in properties))
  if (missing.length > 0) {
    return { error: `Required fields missing from "properties": ${missing.join(', ')}` }
  }
  return { schema: parsed }
}
