import Form from '@rjsf/core'
import type { RJSFSchema, UiSchema } from '@rjsf/utils'
import { useMemo, type ReactNode } from 'react'

import type { JsonSchema } from '../api/types'
import { buildUiSchema, validator } from '../lib/uiSchema'

interface Props {
  inputs: JsonSchema
  formData?: Record<string, unknown>
  onChange?: (data: Record<string, unknown>) => void
  onSubmit?: (data: Record<string, unknown>) => void
  disabled?: boolean
  preview?: boolean
  children?: ReactNode
}

export function CapabilityForm({ inputs, formData, onChange, onSubmit, disabled, preview, children }: Props) {
  const uiSchema = useMemo<UiSchema>(() => {
    const generated = buildUiSchema(inputs)
    return preview ? { ...generated, 'ui:submitButtonOptions': { norender: true } } : generated
  }, [inputs, preview])

  return (
    <Form
      className="capability-form"
      tagName={preview ? 'div' : undefined}
      schema={inputs as RJSFSchema}
      uiSchema={uiSchema}
      validator={validator}
      formData={formData}
      disabled={disabled}
      showErrorList={false}
      noHtml5Validate
      onChange={(event) => onChange?.(event.formData)}
      onSubmit={(event) => onSubmit?.(event.formData)}
    >
      {children}
    </Form>
  )
}
