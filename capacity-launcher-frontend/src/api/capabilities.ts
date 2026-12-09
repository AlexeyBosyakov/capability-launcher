import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { request } from './client'
import type { BundleFile, CapabilityDetail, CapabilitySummary, Manifest } from './types'

export const capabilityKeys = {
  all: ['capabilities'] as const,
  detail: (id: string) => ['capabilities', id] as const,
}

export function useCapabilities() {
  return useQuery({
    queryKey: capabilityKeys.all,
    queryFn: () => request<CapabilitySummary[]>('/capabilities'),
  })
}

export function useCapability(id: string, options: { enabled?: boolean } = {}) {
  return useQuery({
    queryKey: capabilityKeys.detail(id),
    queryFn: () => request<CapabilityDetail>(`/capabilities/${id}`),
    enabled: options.enabled ?? true,
    refetchInterval: (query) => (query.state.data?.envStatus === 'building' ? 2000 : false),
  })
}

export interface SaveCapabilityInput {
  id?: string
  manifest: Manifest
  files: BundleFile[]
  force?: boolean
}

function toFormData({ manifest, files }: SaveCapabilityInput): FormData {
  const form = new FormData()
  form.append('name', manifest.name)
  form.append('entrypoint', manifest.entrypoint)
  form.append('inputs', manifest.inputs)
  if (manifest.description.trim()) {
    form.append('description', manifest.description)
  }
  for (const { path, file } of files) {
    form.append('files', file, path)
  }
  return form
}

export function useSaveCapability() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (input: SaveCapabilityInput) => {
      const body = toFormData(input)
      if (input.id === undefined) {
        return request<CapabilityDetail>('/capabilities', { method: 'POST', body })
      }
      const query = input.force ? '?force=true' : ''
      return request<CapabilityDetail>(`/capabilities/${input.id}${query}`, { method: 'PUT', body })
    },
    onSuccess: (capability) => {
      queryClient.setQueryData(capabilityKeys.detail(capability.id), capability)
      return queryClient.invalidateQueries({ queryKey: capabilityKeys.all })
    },
  })
}

export function useDeleteCapability() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, force }: { id: string; force?: boolean }) =>
      request<void>(`/capabilities/${id}${force ? '?force=true' : ''}`, { method: 'DELETE' }),
    onSuccess: (_, { id }) => {
      queryClient.removeQueries({ queryKey: capabilityKeys.detail(id) })
      return queryClient.invalidateQueries({ queryKey: capabilityKeys.all, exact: true })
    },
  })
}
