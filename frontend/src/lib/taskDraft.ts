import { taskNameError } from './taskName'
import { displayZone } from './timezone'
import { splitAddress, withParams, requestBodyFields, encodedForm } from './monitor'
import type {
  AssertionKind,
  AssertionSpec,
  ExtractorKind,
  ExtractRule,
  HttpMethod,
  PresetTag,
  LoadSpec,
  NotifyCategory,
  PluginInfo,
  ProxyConfig,
  RequestSpec,
  Task,
  TaskCreate,
  TaskType,
  TargetType,
} from '@/types/api'

export function pluginOptions(items: PluginInfo[]) {
  return items.map((item) => ({
    value: item.name,
    label: item.name + (item.implemented ? '' : '（未实现）'),
  }))
}

export interface Pair {
  key: string
  value: string
}

export interface RuleDraft {
  value_type?: 'text' | 'integer'
  name: string
  kind: ExtractorKind
  expression: string
  attribute: string
}

export interface AssertionDraft {
  kind: AssertionKind
  expected: string
  path: string
}

export type BodyMode = 'none' | 'json' | 'form' | 'raw'
export const PROXY_SCHEMES = ['http', 'https', 'socks5', 'socks5h'] as const
export type ProxyScheme = (typeof PROXY_SCHEMES)[number]
export type ProxyInputMode = 'fields' | 'url'

export interface TaskDraft {
  name: string
  description: string
  enabled: boolean
  schedule: string
  scheduleTimezone: TaskCreate['schedule_timezone']
  targetType: TargetType
  compareEnabled: boolean
  logRetention: Task['log_retention']
  method: HttpMethod
  url: string
  timeoutSeconds: string
  followRedirects: boolean
  verifyTls: boolean
  headers: Pair[]
  query: Pair[]
  originalSearch: string
  cookies: Pair[]
  bodyMode: BodyMode
  importedBodyMode: BodyMode | null
  jsonText: string
  formPairs: Pair[]
  rawBody: string
  requester: string
  proxyProvider: string
  proxyInputMode: ProxyInputMode
  proxyScheme: ProxyScheme
  proxyServer: string
  proxyPort: string
  proxyUsername: string
  proxyPassword: string
  proxyUrl: string
  proxyUrls: string
  proxyEndpoint: string
  rules: RuleDraft[]
  tags: PresetTag[]
  assertions: AssertionDraft[]
  concurrency: string
  qps: string
  durationSeconds: string
  requestCount: string
  notifyProvider: string
  notifyEnabled: boolean
  webhookUrl: string
  notifyOn: Record<NotifyCategory, boolean>
}

export type DraftResult = { ok: true; body: TaskCreate } | { ok: false; message: string }

const MIN_TIMEOUT = 0.1
const MAX_TIMEOUT = 120
const MAX_CONCURRENCY = 50
const MAX_QPS = 100
const MAX_DURATION = 60
const MAX_REQUESTS = 200

function pairsFrom(record: Record<string, string> | null | undefined): Pair[] {
  if (!record) return []
  return Object.entries(record).map(([key, value]) => ({ key, value }))
}

function textParam(params: Record<string, unknown>, key: string): string {
  const value = params[key]
  return typeof value === 'string' ? value : ''
}

function listParam(params: Record<string, unknown>, key: string): string {
  const value = params[key]
  if (!Array.isArray(value)) return ''
  return value.filter((item): item is string => typeof item === 'string').join('\n')
}

export function emptyDraft(taskType: TaskType): TaskDraft {
  return {
    name: '',
    description: '',
    enabled: true,
    scheduleTimezone: displayZone.value,
    schedule: taskType === 'load_test' ? '0 * * * *' : 'every 5 minutes',
    targetType: taskType === 'page_change' ? 'html' : 'auto',
    compareEnabled: true,
    logRetention: 'forever',
    method: 'GET',
    url: 'https://',
    timeoutSeconds: '30',
    followRedirects: true,
    verifyTls: true,
    headers: [],
    query: [],
    originalSearch: '',
    cookies: [],
    bodyMode: 'none',
    importedBodyMode: null,
    jsonText: '',
    formPairs: [],
    rawBody: '',
    requester: 'httpx',
    proxyProvider: 'direct',
    ...emptyProxyFields(),
    proxyUrls: '',
    proxyEndpoint: '',
    rules: taskType === 'page_change' ? [defaultRule('html')] : [],
    tags: [],
    assertions: taskType === 'api_check' ? [{ kind: 'status', expected: '200', path: '' }] : [],
    concurrency: '2',
    qps: '',
    durationSeconds: '',
    requestCount: '10',
    notifyProvider: 'none',
    notifyEnabled: true,
    webhookUrl: '',
    notifyOn: { change: true, failure: true, block: true },
  }
}

export function draftFromTask(task: Task): TaskDraft {
  const request = task.request
  const address = splitAddress(request.url, request.query)
  const notifyOn: Record<NotifyCategory, boolean> = {
    change: task.notify.on.includes('change'),
    failure: task.notify.on.includes('failure'),
    block: task.notify.on.includes('block'),
  }
  return {
    name: task.name,
    description: task.description,
    enabled: task.enabled,
    schedule: task.schedule.expression,
    scheduleTimezone: task.schedule.timezone ?? 'UTC',
    targetType: task.target_type ?? 'auto',
    compareEnabled: task.compare_enabled ?? true,
    logRetention: task.log_retention ?? 'forever',
    method: request.method,
    url: address.url,
    timeoutSeconds: String(request.timeout_seconds),
    followRedirects: request.follow_redirects,
    verifyTls: request.verify_tls,
    headers: pairsFrom(request.headers),
    query: address.query,
    originalSearch: address.original,
    cookies: pairsFrom(request.cookies),
    ...requestBodyFields(request),
    requester: task.requester.name,
    proxyProvider: task.proxy.provider,
    ...proxyFieldsFromParams(task.proxy.params),
    proxyUrls: listParam(task.proxy.params, 'urls'),
    proxyEndpoint: textParam(task.proxy.params, 'endpoint'),
    tags: task.tags ?? [],
    rules: task.extract_rules.map((rule) => ({
      value_type: rule.value_type ?? 'text',
      name: rule.name,
      kind: rule.kind,
      expression: rule.expression,
      attribute: rule.attribute ?? '',
    })),
    assertions: task.assertions.map((item) => ({
      kind: item.kind,
      expected: item.expected,
      path: item.path ?? '',
    })),
    concurrency: String(task.load?.concurrency ?? 2),
    qps: task.load?.qps === null || task.load?.qps === undefined ? '' : String(task.load.qps),
    durationSeconds:
      task.load?.duration_seconds === null || task.load?.duration_seconds === undefined
        ? ''
        : String(task.load.duration_seconds),
    requestCount:
      task.load?.request_count === null || task.load?.request_count === undefined
        ? ''
        : String(task.load.request_count),
    notifyProvider: task.notify.provider,
    notifyEnabled: task.notify.enabled ?? task.notify.on.length > 0,
    webhookUrl: textParam(task.notify.params, 'url'),
    notifyOn,
  }
}

function pairsToRecord(pairs: Pair[], label: string): Record<string, string> | string {
  const record: Record<string, string> = {}
  for (const pair of pairs) {
    const key = pair.key.trim()
    if (!key && !pair.value.trim()) continue
    if (!key) return `${label}的名称不能为空`
    if (key in record) return `${label}「${key}」重复了`
    record[key] = pair.value
  }
  return record
}

function numberInRange(
  text: string,
  label: string,
  min: number,
  max: number,
  integer = false,
): number | string {
  const value = Number(text)
  if (!Number.isFinite(value) || value < min || value > max) {
    return `${label}需要在 ${min} 到 ${max} 之间`
  }
  if (integer && !Number.isInteger(value)) return `${label}需要是整数`
  return value
}

function optionalNumber(text: string, label: string, max: number): number | null | string {
  const trimmed = text.trim()
  if (!trimmed) return null
  const value = Number(trimmed)
  if (!Number.isFinite(value) || value <= 0 || value > max) {
    return `${label}需要是大于 0 且不超过 ${max} 的数字`
  }
  return value
}

export function payloadFromDraft(taskType: TaskType, draft: TaskDraft): DraftResult {
  const name = draft.name.trim()
  const invalidName = taskNameError(name)
  if (invalidName) return { ok: false, message: invalidName }
  const schedule = draft.schedule.trim()
  if (!schedule) return { ok: false, message: '请填写调度表达式' }
  const url = draft.url.trim()
  if (!url) return { ok: false, message: '请填写目标地址' }
  const timeout = numberInRange(draft.timeoutSeconds, '超时时间', MIN_TIMEOUT, MAX_TIMEOUT)
  if (typeof timeout === 'string') return { ok: false, message: timeout }

  const headers = pairsToRecord(draft.headers, '请求头')
  let address: string
  try {
    address = withParams(url, draft.query, draft.originalSearch)
    if (!/^https?:/.test(address)) throw new Error()
  } catch {
    return { ok: false, message: '请填写完整的 HTTP(S) 地址' }
  }
  const cookies = pairsToRecord(draft.cookies, 'Cookie')
  if (typeof headers === 'string') return { ok: false, message: headers }

  if (typeof cookies === 'string') return { ok: false, message: cookies }

  let jsonBody: unknown = null
  let formBody: Record<string, string> | null = null
  let rawBody: string | null = null
  if (draft.bodyMode === 'json') {
    const text = draft.jsonText.trim()
    if (!text) return { ok: false, message: 'JSON 正文不能为空' }
    try {
      const parsed = JSON.parse(text) as unknown
      if (draft.importedBodyMode === 'json') rawBody = draft.jsonText
      else jsonBody = parsed
    } catch {
      return { ok: false, message: 'JSON 正文无法解析' }
    }
  } else if (draft.bodyMode === 'form') {
    if (draft.importedBodyMode === 'form') {
      rawBody = encodedForm(draft.formPairs, draft.rawBody)
    } else {
      const form = pairsToRecord(draft.formPairs, '表单字段')
      if (typeof form === 'string') return { ok: false, message: form }
      formBody = form
    }
  } else if (draft.bodyMode === 'raw') {
    rawBody = draft.rawBody
  }

  const request: RequestSpec = {
    method: draft.method,
    url: address,
    headers,
    query: {},
    json_body: jsonBody,
    form_body: formBody,
    raw_body: rawBody,
    cookies,
    timeout_seconds: timeout,
    follow_redirects: draft.followRedirects,
    verify_tls: draft.verifyTls,
  }

  const proxy = proxyConfig(draft)
  if ('message' in proxy) return { ok: false, message: proxy.message }

  const rules = collectRules(taskType, draft.rules, draft.targetType)
  if ('message' in rules) return { ok: false, message: rules.message }
  const assertions = collectAssertions(draft.assertions)
  if ('message' in assertions) return { ok: false, message: assertions.message }
  const load = collectLoad(taskType, draft)
  if (load && 'message' in load) return { ok: false, message: load.message }

  const notifyOn = (Object.keys(draft.notifyOn) as NotifyCategory[]).filter(
    (key) => draft.notifyOn[key],
  )
  if (draft.notifyEnabled && draft.notifyProvider === 'webhook' && !draft.webhookUrl.trim()) {
    return { ok: false, message: 'Webhook 需要填写接收地址' }
  }

  return {
    ok: true,
    body: {
      name,
      description: draft.description.trim(),
      enabled: draft.enabled,
      schedule,
      schedule_timezone: draft.scheduleTimezone,
      task_type: taskType,
      target_type: draft.targetType,
      compare_enabled: draft.compareEnabled,
      log_retention: draft.logRetention,
      request,
      requester: { name: draft.requester, params: {} },
      proxy: proxy.config,
      extract_rules: rules.rules,
      tags: draft.tags,
      assertions: assertions.assertions,
      load: load && 'spec' in load ? load.spec : null,
      notify: {
        enabled: draft.notifyEnabled,
        provider: draft.notifyProvider,
        params: draft.notifyProvider === 'webhook' ? { url: draft.webhookUrl.trim() } : {},
        on: notifyOn,
      },
    },
  }
}

function emptyProxyFields(): Pick<
  TaskDraft,
  | 'proxyInputMode'
  | 'proxyScheme'
  | 'proxyServer'
  | 'proxyPort'
  | 'proxyUsername'
  | 'proxyPassword'
  | 'proxyUrl'
> {
  return {
    proxyInputMode: 'fields',
    proxyScheme: 'http',
    proxyServer: '',
    proxyPort: '',
    proxyUsername: '',
    proxyPassword: '',
    proxyUrl: '',
  }
}

function isProxyScheme(value: string): value is ProxyScheme {
  return PROXY_SCHEMES.some((scheme) => scheme === value)
}

function proxyFieldsFromParams(
  params: Record<string, unknown>,
): ReturnType<typeof emptyProxyFields> {
  const proxyUrl = textParam(params, 'url')
  const schemeText = (textParam(params, 'scheme') || textParam(params, 'type')).toLowerCase()
  const normalized = schemeText === 'socks' ? 'socks5' : schemeText
  const server = textParam(params, 'server') || textParam(params, 'host')
  const portRaw = params.port
  const port = typeof portRaw === 'number' || typeof portRaw === 'string' ? String(portRaw) : ''
  if (server && port && isProxyScheme(normalized)) {
    return {
      proxyInputMode: 'fields',
      proxyScheme: normalized,
      proxyServer: server,
      proxyPort: port,
      proxyUsername: textParam(params, 'username'),
      proxyPassword: textParam(params, 'password'),
      proxyUrl,
    }
  }
  const fromUrl = proxyUrl ? fieldsFromProxyUrl(proxyUrl) : null
  if (fromUrl) return fromUrl
  return { ...emptyProxyFields(), proxyInputMode: proxyUrl ? 'url' : 'fields', proxyUrl }
}

function fieldsFromProxyUrl(proxyUrl: string): ReturnType<typeof emptyProxyFields> | null {
  let parsed: URL
  try {
    parsed = new URL(proxyUrl)
  } catch {
    return null
  }
  const scheme = parsed.protocol.replace(/:$/, '')
  if (!isProxyScheme(scheme) || !parsed.hostname || parsed.port === '') return null
  if ((parsed.pathname !== '' && parsed.pathname !== '/') || parsed.search || parsed.hash)
    return null
  try {
    return {
      proxyInputMode: 'fields',
      proxyScheme: scheme,
      proxyServer: parsed.hostname,
      proxyPort: parsed.port,
      proxyUsername: decodeURIComponent(parsed.username),
      proxyPassword: decodeURIComponent(parsed.password),
      proxyUrl,
    }
  } catch {
    return null
  }
}

function proxyConfig(draft: TaskDraft): { config: ProxyConfig } | { message: string } {
  if (draft.proxyProvider === 'static') {
    if (draft.proxyInputMode === 'url') {
      if (!draft.proxyUrl.trim()) return { message: '请填写代理 URL' }
      return { config: { provider: 'static', params: { url: draft.proxyUrl.trim() } } }
    }
    const server = draft.proxyServer.trim()
    if (!server) return { message: '请填写代理服务器' }
    if (!/^\d+$/.test(draft.proxyPort.trim()))
      return { message: '代理端口需要是 1 到 65535 的整数' }
    const port = Number(draft.proxyPort.trim())
    if (port < 1 || port > 65535) return { message: '代理端口需要是 1 到 65535 的整数' }
    const username = draft.proxyUsername.trim()
    if (draft.proxyPassword && !username) return { message: '填写密码时也要填写用户名' }
    const params: Record<string, unknown> = {
      scheme: draft.proxyScheme,
      server,
      port,
    }
    if (username) params.username = username
    if (draft.proxyPassword) params.password = draft.proxyPassword
    return { config: { provider: 'static', params } }
  }
  if (draft.proxyProvider === 'rotating') {
    const urls = draft.proxyUrls
      .split(/\n+/)
      .map((item) => item.trim())
      .filter(Boolean)
    if (urls.length === 0) return { message: '轮询代理至少需要一个 URL' }
    return { config: { provider: 'rotating', params: { urls } } }
  }
  if (draft.proxyProvider === 'pool_api') {
    return {
      config: {
        provider: 'pool_api',
        params: draft.proxyEndpoint.trim() ? { endpoint: draft.proxyEndpoint.trim() } : {},
      },
    }
  }
  return { config: { provider: draft.proxyProvider || 'direct', params: {} } }
}

function collectRules(
  taskType: TaskType,
  drafts: RuleDraft[],
  targetType: TargetType,
): { rules: ExtractRule[] } | { message: string } {
  if (taskType !== 'page_change') return { rules: [] }
  const rules: ExtractRule[] = []
  const names = new Set<string>()
  for (const draft of drafts) {
    const name = draft.name.trim()
    const expression = draft.expression.trim()
    if (!name && !expression) continue
    if (!name || !expression) return { message: '提取规则的名称和表达式都要填写' }
    if (names.has(name)) return { message: `提取字段「${name}」重复了` }
    if (!extractorAllowed(targetType, draft.kind)) {
      return { message: `字段「${name}」的提取方式与检测对象不匹配，请修改提取方式` }
    }
    if (draft.kind === 'markdown' && (draft.attribute.trim() || expression.includes('::'))) {
      return { message: 'Markdown 提取需要 CSS 元素选择器，属性请留空' }
    }
    names.add(name)
    rules.push({
      name,
      kind: draft.kind,
      expression,
      value_type: draft.value_type ?? 'text',
      attribute: draft.attribute.trim() || null,
    })
  }
  if (rules.length === 0) return { message: '内容监控至少需要一条提取规则' }
  return { rules }
}

const TEXT_CLEANERS: ExtractorKind[] = ['regex', 'filter', 'python', 'ai']

export function extractorAllowed(targetType: TargetType, kind: ExtractorKind): boolean {
  if (targetType === 'auto') return true
  if (targetType === 'html') return kind !== 'jsonpath'
  if (targetType === 'json') return kind === 'jsonpath' || TEXT_CLEANERS.includes(kind)
  return TEXT_CLEANERS.includes(kind)
}

export const PRESET_RULES: Record<PresetTag, RuleDraft> = {
  标题: { name: '标题', kind: 'css', expression: 'h1', attribute: '' },
  正文: { name: '正文', kind: 'markdown', expression: 'article, main, body', attribute: '' },
  价格: {
    name: '价格',
    kind: 'regex',
    expression: '(?:¥|￥|\\$)\\s*\\d+(?:\\.\\d+)?',
    attribute: '',
  },
  库存: { name: '库存', kind: 'regex', expression: '库存\\s*[:：]?\\s*\\d+', attribute: '' },
  公告: { name: '公告', kind: 'css', expression: '.notice, .announcement', attribute: '' },
  链接: { name: '链接', kind: 'css', expression: 'a', attribute: 'href' },
  版本: { name: '版本', kind: 'regex', expression: 'v?\\d+\\.\\d+(?:\\.\\d+)?', attribute: '' },
  状态: { name: '状态', kind: 'regex', expression: '状态\\s*[:：]?\\s*\\S+', attribute: '' },
}

export function expressionPlaceholder(kind: ExtractorKind): string {
  if (kind === 'filter') return 'strip_html|collapse_space'
  if (kind === 'python') return 'strip_html'
  if (kind === 'ai') return '只保留价格和库存'
  return '表达式'
}

export function defaultRule(targetType: TargetType): RuleDraft {
  if (targetType === 'json') {
    return {
      name: 'JSON 内容',
      kind: 'jsonpath',
      expression: '$',
      attribute: '',
      value_type: 'text',
    }
  }
  if (targetType === 'text') {
    return { name: '正文', kind: 'regex', expression: '[\\s\\S]+', attribute: '' }
  }
  return { name: '页面内容', kind: 'markdown', expression: 'body', attribute: '' }
}

function collectAssertions(
  drafts: AssertionDraft[],
): { assertions: AssertionSpec[] } | { message: string } {
  const assertions: AssertionSpec[] = []
  for (const draft of drafts) {
    const expected = draft.expected.trim()
    if (!expected && !draft.path.trim()) continue
    if (!expected) return { message: '断言需要填写期望值' }
    if ((draft.kind === 'jsonpath' || draft.kind === 'header') && !draft.path.trim()) {
      return { message: 'JSONPath 和响应头断言需要填写 path' }
    }
    assertions.push({
      kind: draft.kind,
      expected,
      path: draft.path.trim() || null,
    })
  }
  return { assertions }
}

function collectLoad(
  taskType: TaskType,
  draft: TaskDraft,
): { spec: LoadSpec } | { message: string } | null {
  if (taskType !== 'load_test') return null
  const concurrency = numberInRange(draft.concurrency, '并发', 1, MAX_CONCURRENCY, true)
  if (typeof concurrency === 'string') return { message: concurrency }
  const qps = optionalNumber(draft.qps, 'QPS', MAX_QPS)
  if (typeof qps === 'string') return { message: qps }
  const duration = optionalNumber(draft.durationSeconds, '持续时间', MAX_DURATION)
  if (typeof duration === 'string') return { message: duration }
  const count = optionalNumber(draft.requestCount, '请求次数', MAX_REQUESTS)
  if (typeof count === 'string') return { message: count }
  return {
    spec: {
      concurrency,
      qps,
      duration_seconds: duration,
      request_count: count === null ? null : Math.round(count),
    },
  }
}
