export type TaskType = 'page_change' | 'api_check' | 'load_test'
export type Outcome =
  'baseline' | 'changed' | 'unchanged' | 'success' | 'failure' | 'blocked' | 'empty' | 'timeout'
export type HttpMethod = 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE' | 'HEAD' | 'OPTIONS'
export type NotifyCategory = 'change' | 'failure' | 'block'
export type DeliveryStatus = 'sent' | 'skipped' | 'failed' | 'not_implemented'
export type DiffStatus = 'added' | 'removed' | 'modified' | 'unchanged'
export type ExtractorKind =
  'css' | 'xpath' | 'jsonpath' | 'regex' | 'markdown' | 'filter' | 'python' | 'ai'
export type PresetTag = '标题' | '正文' | '价格' | '库存' | '公告' | '链接' | '版本' | '状态'
export type TargetType = 'auto' | 'html' | 'json' | 'text'
export type AssertionKind = 'status' | 'latency_ms' | 'body_contains' | 'jsonpath' | 'header'

export interface ErrorBody {
  code: string
  message: string
  details: Record<string, unknown>
}

export interface Health {
  status: 'ok' | 'degraded'
  service: string
  mongo: 'ok' | 'down' | 'skipped'
  edition?: 'community' | 'hosted'
}

export interface Schedule {
  timezone: string
  kind: 'cron' | 'interval'
  expression: string
  interval_seconds: number | null
}

export interface RequestSpec {
  method: HttpMethod
  url: string
  headers: Record<string, string>
  query: Record<string, string>
  json_body: unknown
  form_body: Record<string, string> | null
  raw_body: string | null
  cookies: Record<string, string>
  timeout_seconds: number
  follow_redirects: boolean
  verify_tls: boolean
}

export interface NamedConfig {
  name: string
  params: Record<string, unknown>
}

export interface ProxyConfig {
  provider: string
  params: Record<string, unknown>
}

export interface ExtractRule {
  value_type?: 'text' | 'integer'
  name: string
  kind: ExtractorKind
  expression: string
  attribute: string | null
}

export interface AssertionSpec {
  kind: AssertionKind
  expected: string
  path: string | null
}

export interface LoadSpec {
  concurrency: number
  qps: number | null
  duration_seconds: number | null
  request_count: number | null
}

export interface NotifySpec {
  enabled: boolean
  provider: string
  params: Record<string, unknown>
  on: NotifyCategory[]
}

export interface Task {
  is_public: boolean
  id: string
  name: string
  description: string
  enabled: boolean
  schedule: Schedule
  task_type: TaskType
  target_type: TargetType
  compare_enabled: boolean
  log_retention: 'forever' | '30d' | 'errors_only'
  request: RequestSpec
  requester: NamedConfig
  proxy: ProxyConfig
  extract_rules: ExtractRule[]
  assertions: AssertionSpec[]
  load: LoadSpec | null
  notify: NotifySpec
  tags?: PresetTag[]
  next_run_at: string
  last_run_at: string | null
  last_outcome: Outcome | null
  running: boolean
  created_at: string
  updated_at: string
}

export interface TaskCreate {
  name: string
  description: string
  enabled: boolean
  schedule: string
  schedule_timezone: Schedule['timezone']
  task_type: TaskType
  target_type: TargetType
  compare_enabled: boolean
  log_retention: 'forever' | '30d' | 'errors_only'
  request: RequestSpec
  requester: NamedConfig
  proxy: ProxyConfig
  extract_rules: ExtractRule[]
  assertions: AssertionSpec[]
  load: LoadSpec | null
  notify: NotifySpec
  tags: PresetTag[]
}

export interface FieldDiff {
  name: string
  status: DiffStatus
  before: string[]
  after: string[]
  lines: DiffLine[]
}

export interface DiffLine {
  status: DiffStatus
  before: string | null
  after: string | null
  before_number: number | null
  after_number: number | null
}

export interface DiffResult {
  changed: boolean
  fields: FieldDiff[]
}

export interface LoadSample {
  status_code: number | null
  outcome: Outcome
  latency_ms: number | null
  error_type: string | null
}

export interface LoadSummary {
  total: number
  succeeded: number
  failed: number
  blocked: number
  timeouts: number
  latency_ms_p50: number | null
  latency_ms_p95: number | null
  status_histogram: Record<string, number>
  samples: LoadSample[]
}

export type RunPoint = Pick<
  RunSummary,
  'id' | 'started_at' | 'latency_ms' | 'status_code' | 'outcome'
>
export interface TaskActivityData {
  runs: RunPoint[]
  samples: { started_at: string; metrics: Record<string, number> }[]
}
export type PublicTask = Pick<
  Task,
  'id' | 'name' | 'task_type' | 'enabled' | 'running' | 'last_run_at' | 'last_outcome'
> & { metrics: string[] }
export type PublicDetail = PublicTask & { runs: Omit<RunPoint, 'id'>[] }
export interface RunSummary {
  body_retained: boolean
  recovered: boolean
  expires_at: string | null
  id: string
  task_id: string
  task_name: string
  task_type: TaskType
  outcome: Outcome
  error_type: string | null
  summary: string
  started_at: string
  finished_at: string | null
  latency_ms: number | null
  status_code: number | null
}

export interface Run extends RunSummary {
  log_retained: boolean
  metrics?: Record<string, number>
  error_message: string | null
  headers: Record<string, string>
  body: string
  body_truncated: boolean
  extracted: Record<string, string[]>
  previous: Record<string, string[]> | null
  diff: DiffResult | null
  load: LoadSummary | null
  final_url: string | null
  requester: string
  proxy_label: string | null
  created_at: string
}

export interface Notification {
  id: string
  task_id: string
  task_name: string
  run_id: string
  run_available: boolean
  category: NotifyCategory
  outcome: Outcome
  title: string
  message: string
  provider: string
  delivery: DeliveryStatus
  delivery_detail: string | null
  read: boolean
  created_at: string
}

export interface PluginInfo {
  slot: string
  name: string
  description: string
  implemented: boolean
}

export interface Stats {
  tasks: number
  enabled: number
  page_change: number
  api_check: number
  load_test: number
  runs_today: number
  changed_today: number
  problems_today: number
  unread_notifications: number
}

export interface Page<T> {
  items: T[]
  total: number
  limit: number
  offset: number
}

export interface FetchEnvelope {
  outcome: Outcome
  error_type: string | null
  error_message: string | null
  status_code: number | null
  latency_ms: number | null
  headers: Record<string, string>
  body: string
  body_truncated: boolean
  final_url: string | null
  requester: string
}

export interface AuthConfig {
  auth_enabled: boolean
  oauth_configured: boolean
  edition: 'community' | 'hosted'
  login_url: string
}

export interface User {
  id: string
  issuer: string
  sub: string
  uid: number | null
  handle: string
  nickname: string
  avatar_url: string | null
  email: string | null
  email_verified: boolean
  vip_tier: string
  is_vip: boolean
  is_admin: boolean
  disabled: boolean
  created_at: string
  last_login_at: string
}

export interface AdminUserSummary {
  user: User
  task_count: number
  enabled_task_count: number
  run_count: number
}

export interface AdminOverview {
  total_users: number
  active_users: number
  admin_users: number
  disabled_users: number
  stats: Stats
}
