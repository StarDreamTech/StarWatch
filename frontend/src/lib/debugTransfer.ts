import type { RequestSpec, FetchEnvelope } from '@/types/api'

// Only keep the handoff in memory; request credentials are not persisted in browser storage.
let pending: { request: RequestSpec; requester: string; response?: FetchEnvelope } | null = null

export function handoffDebugRequest(
  request: RequestSpec,
  requester: string,
  response?: FetchEnvelope,
) {
  pending = { request, requester, response }
}

export function takeDebugRequest() {
  const value = pending
  pending = null
  return value
}
