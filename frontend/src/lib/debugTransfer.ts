import type { RequestSpec } from '@/types/api'

// Only keep the handoff in memory; request credentials are not persisted in browser storage.
let pending: { request: RequestSpec; requester: string } | null = null

export function handoffDebugRequest(request: RequestSpec, requester: string) {
  pending = { request, requester }
}

export function takeDebugRequest() {
  const value = pending
  pending = null
  return value
}
