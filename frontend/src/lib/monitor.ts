import type { ExtractRule, FetchEnvelope, RequestSpec } from '@/types/api'
import type { BodyMode, Pair, RuleDraft } from './taskDraft'

export type Library = 'requests' | 'httpx' | 'curl_cffi'
export interface HistoryEntry {
  id: string
  saved_at: string
  request: RequestSpec
  libraries: Library[]
  redacted: boolean
}
export interface MonitorTemplate {
  id: string
  name: string
  endpoint: string
  library: Library
  parameter: string
  label: string
  rules: ExtractRule[]
}
export const bilibili: MonitorTemplate = {
  id: 'bilibili',
  name: 'B 站粉丝与关注',
  endpoint: 'https://api.bilibili.com/x/relation/stat',
  library: 'requests',
  parameter: 'vmid',
  label: 'B 站账号 UID',
  rules: [
    {
      name: '粉丝数',
      expression: '$.data.follower',
      kind: 'jsonpath',
      value_type: 'integer',
      attribute: null,
    },
    {
      name: '关注数',
      expression: '$.data.following',
      kind: 'jsonpath',
      value_type: 'integer',
      attribute: null,
    },
  ],
}

export function splitAddress(raw: string, extra: Record<string, string> = {}) {
  const url = new URL(raw)
  const query = [...url.searchParams, ...Object.entries(extra)].map(([key, value]) => ({
    key,
    value,
  }))
  const original = url.search
  url.hash = ''
  url.search = ''
  return { url: url.href, query, original }
}

// Preserve duplicate keys, ordering and raw encoding unless a value actually changed.
export function withParams(raw: string, rows: Pair[], original: string) {
  const url = new URL(raw)
  if (url.search) return url.href
  url.search = encodedForm(rows, original.startsWith('?') ? original.slice(1) : original)
  return url.href
}

// Use the same editor and preserve the original wire format across import, restore and task edit.
export function requestBodyFields(spec: RequestSpec) {
  const contentType = Object.entries(spec.headers)
    .find(([key]) => key.toLowerCase() === 'content-type')?.[1]
    .split(';')[0]
    .trim()
    .toLowerCase()
  let bodyMode: BodyMode = 'none'
  if (spec.json_body != null) bodyMode = 'json'
  else if (spec.form_body) bodyMode = 'form'
  else if (spec.raw_body != null) {
    if (contentType === 'application/x-www-form-urlencoded') bodyMode = 'form'
    else if (contentType === 'application/json' || contentType?.endsWith('+json')) {
      try {
        JSON.parse(spec.raw_body)
        bodyMode = 'json'
      } catch {
        bodyMode = 'raw'
      }
    } else bodyMode = 'raw'
  }
  const rawBody = spec.raw_body ?? ''
  const jsonText =
    spec.json_body != null
      ? JSON.stringify(spec.json_body, null, 2)
      : bodyMode === 'json'
        ? rawBody
        : ''
  const formPairs =
    bodyMode === 'form'
      ? [...new URLSearchParams(spec.form_body ?? rawBody)].map(([key, value]) => ({ key, value }))
      : []
  return {
    bodyMode,
    rawBody,
    jsonText,
    formPairs,
    importedBodyMode: spec.raw_body != null ? bodyMode : null,
  }
}

export function encodedForm(rows: Pair[], original?: string) {
  const params = rows.filter((r) => r.key || r.value).map((r) => [r.key, r.value])
  if (
    original != null &&
    JSON.stringify([...new URLSearchParams(original)]) === JSON.stringify(params)
  )
    return original
  return new URLSearchParams(params).toString()
}

export function formattedBody(body: string) {
  try {
    return JSON.stringify(JSON.parse(body), null, 2)
  } catch {
    return body
  }
}

export function responseKind(response: FetchEnvelope) {
  try {
    JSON.parse(response.body)
    return 'json'
  } catch {
    const mime =
      Object.entries(response.headers).find(([key]) => key.toLowerCase() === 'content-type')?.[1] ??
      ''
    if (mime.includes('json')) return 'json'
    return mime.includes('html') || response.body.trimStart().startsWith('<') ? 'html' : 'text'
  }
}

export function jsonFields(body: string) {
  const fields: (RuleDraft & { sample: string })[] = []
  function walk(node: unknown, path: string, key: string, depth: number) {
    if (depth > 24 || fields.length >= 300 || path.length > 500) return
    if (node !== null && typeof node === 'object') {
      for (const [k, v] of Object.entries(node)) {
        const part = Array.isArray(node)
          ? '[' + k + ']'
          : /^[a-zA-Z_][a-zA-Z0-9_]*$/.test(k)
            ? '.' + k
            : '[' + JSON.stringify(k) + ']'
        walk(v, path + part, k, depth + 1)
        if (fields.length >= 300) break
      }
      return
    }
    const known = bilibili.rules.find((r) => r.expression === path)
    fields.push({
      name: known?.name ?? key,
      expression: path,
      kind: 'jsonpath',
      attribute: '',
      value_type: Number.isSafeInteger(node) ? 'integer' : 'text',
      sample: String(node).slice(0, 90),
    })
  }
  walk(JSON.parse(body), '$', '内容', 0)
  return fields
}
