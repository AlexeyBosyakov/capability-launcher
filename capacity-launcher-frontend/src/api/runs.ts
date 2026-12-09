import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { buildJsonBody, request } from './client'
import type { Run } from './types'

const POLL_MS = 1500

export const runKeys = {
  list: (capabilityId: string) => ['capabilities', capabilityId, 'runs'] as const,
  detail: (capabilityId: string, runId: string) => ['capabilities', capabilityId, 'runs', runId] as const,
}

export function useRuns(capabilityId: string) {
  return useQuery({
    queryKey: runKeys.list(capabilityId),
    queryFn: () => request<Run[]>(`/capabilities/${capabilityId}/runs`),
    refetchInterval: (query) => (query.state.data?.some((run) => run.status === 'running') ? POLL_MS : false),
  })
}

export function useRun(capabilityId: string, runId: string) {
  return useQuery({
    queryKey: runKeys.detail(capabilityId, runId),
    queryFn: () => request<Run>(`/capabilities/${capabilityId}/runs/${runId}`),
    refetchInterval: (query) => (query.state.data?.status === 'running' ? POLL_MS : false),
  })
}

export function useStartRun(capabilityId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (params: Record<string, unknown>) =>
      request<Run>(`/capabilities/${capabilityId}/runs`, { method: 'POST', ...buildJsonBody({ params }) }),
    onSuccess: (run) => {
      queryClient.setQueryData(runKeys.detail(capabilityId, run.id), run)
      return queryClient.invalidateQueries({ queryKey: runKeys.list(capabilityId) })
    },
  })
}
