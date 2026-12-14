<script setup lang="ts">
import AppSelect from '@/components/common/AppSelect.vue'
import SchedulePanel from '@/components/common/SchedulePanel.vue'
import JsonFields from '@/components/common/JsonFields.vue'
import MetricCharts from '@/components/common/MetricCharts.vue'
import ShareTemplate from '@/components/common/ShareTemplate.vue'
import {
  bilibili,
  splitAddress,
  formattedBody,
  requestBodyFields,
  responseKind,
  type MonitorTemplate,
} from '@/lib/monitor'
import type { FetchEnvelope } from '@/types/api'
import { LayoutTemplate, Play, SlidersHorizontal } from '@lucide/vue'
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ModulePageShell from '@/components/common/ModulePageShell.vue'
import PairEditor from '@/components/common/PairEditor.vue'
import { ApiError, api } from '@/lib/client'
import { takeDebugRequest } from '@/lib/debugTransfer'
import {
  ASSERTION_KINDS,
  CLEAN_FUNCTIONS,
  EXTRACTOR_KINDS,
  EXTRACTOR_LABEL,
  HTTP_METHODS,
  PRESET_TAGS,
  taskListPath,
} from '@/lib/constants'
import { moduleById } from '@/lib/navigation'
import {
  defaultRule,
  draftFromTask,
  emptyDraft,
  expressionPlaceholder,
  extractorAllowed,
  payloadFromDraft,
  PRESET_RULES,
  PROXY_SCHEMES,
  type TaskDraft,
} from '@/lib/taskDraft'
import { useUiStore } from '@/stores/ui'
import type { PluginInfo, PresetTag, Run, Task, TaskType } from '@/types/api'

const NO_ATTRIBUTE = new Set(['markdown', 'filter', 'python', 'ai'])

const route = useRoute()
const router = useRouter()
const ui = useUiStore()
const plugins = ref<PluginInfo[]>([])
const loading = ref(false)
const saving = ref(false)
const error = ref('')
const taskType = computed(() => route.meta.taskType as TaskType)
const editingId = computed(() => (typeof route.params.id === 'string' ? route.params.id : ''))
const current = computed(() => moduleById(route.meta.module))
const draft = reactive<TaskDraft>(emptyDraft('page_change'))

const monitor = computed(() => taskType.value === 'page_change')
const step = ref(1)
const sample = ref<FetchEnvelope>()
const testing = ref(false)
const checking = ref(false)
const template = ref<MonitorTemplate>()
const advanced = ref(false)
const metricNames = ref<string[]>([])
const chartRevision = ref(0)
const preview = ref<{ value?: string; error?: string }[]>([])
const jsonMode = computed(() => draft.targetType === 'json' && !advanced.value)
const canShare = computed(
  () =>
    draft.method === 'GET' &&
    draft.url.startsWith('https://') &&
    draft.query.length &&
    jsonMode.value &&
    draft.rules.length &&
    draft.rules.every((r) => r.kind === 'jsonpath'),
)
let revision = 0
watch(
  () => [
    draft.url,
    draft.query,
    draft.method,
    draft.headers,
    draft.cookies,
    draft.bodyMode,
    draft.rawBody,
    draft.jsonText,
    draft.formPairs,
    draft.requester,
    draft.timeoutSeconds,
    draft.followRedirects,
    draft.verifyTls,
    draft.proxyProvider,
  ],
  () => {
    revision++
    sample.value = undefined
  },
  { deep: true, flush: 'sync' },
)
watch(
  () => [draft.rules, sample.value, draft.targetType],
  () => {
    preview.value = []
    error.value = ''
  },
  { deep: true, flush: 'sync' },
)

function splitQuery() {
  if (!draft.url.includes('?')) return
  try {
    const parsed = splitAddress(draft.url)
    draft.url = parsed.url
    draft.originalSearch = parsed.original
    draft.query = parsed.query
  } catch {
    return
  }
}
function changeType() {
  if (!monitor.value) return
  draft.tags = draft.tags.filter((tag) =>
    extractorAllowed(draft.targetType, PRESET_RULES[tag].kind),
  )
  const allowed = draft.rules.filter((r) => extractorAllowed(draft.targetType, r.kind))
  draft.rules = allowed.length ? allowed : [defaultRule(draft.targetType)]
  advanced.value = draft.targetType === 'json' && draft.rules.some((r) => r.kind !== 'jsonpath')
  for (const rule of draft.rules) rule.value_type ??= 'text'
}
function useSample(response: FetchEnvelope) {
  sample.value = response
  if (response.outcome !== 'success') {
    error.value = response.error_message || '请求未成功，请检查响应'
    return
  }
  if (!editingId.value && !template.value) {
    const kind = responseKind(response)
    if (draft.targetType !== kind) {
      draft.targetType = kind
      changeType()
    }
    if (
      draft.url === bilibili.endpoint &&
      kind === 'json' &&
      draft.rules.length === 1 &&
      draft.rules[0].expression === '$'
    ) {
      draft.rules = bilibili.rules.map((rule) => ({ ...rule, attribute: '' }))
    }
  }
}
async function testRequest() {
  splitQuery()
  error.value = ''
  if (template.value) {
    const value = draft.query[0]?.value.trim()
    if (!value || (template.value.endpoint === bilibili.endpoint && !/^[1-9][0-9]*$/.test(value))) {
      error.value = '请填写有效的' + template.value.label
      return
    }
    draft.query[0].value = value
    draft.name = (template.value.name + ' · ' + value).slice(0, 80)
  }
  const payload = payloadFromDraft('page_change', {
    ...draft,
    name: '试跑',
    schedule: 'every 24 hours',
    rules: [defaultRule(draft.targetType)],
    notifyEnabled: false,
  })
  if (!payload.ok) {
    error.value = payload.message
    return
  }
  if (
    draft.proxyProvider !== 'direct' ||
    [...draft.cookies, ...draft.headers].some((r) => r.value === '********')
  ) {
    error.value = '试跑仅支持直连且凭据完整的请求。已保存任务可使用「立即运行」。'
    return
  }
  const version = revision
  testing.value = true
  sample.value = undefined
  try {
    const [row] = await api<{ response: FetchEnvelope }[]>('/debug/run', {
      method: 'POST',
      body: JSON.stringify({
        request: payload.body.request,
        libraries: [draft.requester],
        extract_links: false,
      }),
    })
    if (version !== revision) return
    useSample(row.response)
    if (row.response.outcome === 'success' && template.value && step.value === 1) {
      step.value = 2
      await validateFields()
    }
  } catch (e) {
    error.value = String(e)
  } finally {
    testing.value = false
  }
}
async function validateFields() {
  error.value = ''
  const names = draft.rules.map((r) => r.name.trim())
  if (
    !names.length ||
    names.some((n) => !n) ||
    new Set(names).size !== names.length ||
    draft.rules.some((r) => !r.expression.trim())
  ) {
    error.value = '请填写不同的字段名称和对应的提取路径'
    return false
  }
  if (!sample.value?.body || !jsonMode.value) return true
  checking.value = true
  const current = preview.value
  try {
    const result = await api<typeof preview.value>('/debug/preview', {
      method: 'POST',
      body: JSON.stringify({
        body: sample.value.body,
        rules: draft.rules.map((r) => ({
          ...r,
          name: r.name.trim(),
          expression: r.expression.trim(),
          attribute: null,
        })),
      }),
    })
    if (current !== preview.value) return false
    preview.value = result
    if (result.some((r) => r.error)) {
      error.value = '部分字段提取失败，请检查路径或调整字段类型'
      return false
    }
    return true
  } catch (e) {
    error.value = String(e)
    return false
  } finally {
    checking.value = false
  }
}
async function go(target: number) {
  error.value = ''
  if (target > 1) {
    splitQuery()
    if (template.value && sample.value?.outcome !== 'success') {
      await testRequest()
      return
    }
    if (
      !(draft.url.startsWith('https://') || draft.url.startsWith('http://')) ||
      !URL.canParse(draft.url)
    ) {
      error.value = '请填写完整的目标地址'
      return
    }
    if (!draft.name) draft.name = new URL(draft.url).hostname + ' 监控'
  }
  if (target === 3 && !(await validateFields())) {
    step.value = 2
    return
  }
  step.value = target
}
function togglePreset(tag: PresetTag) {
  const preset = PRESET_RULES[tag]
  const selected = draft.tags.includes(tag)
  if (selected) {
    draft.tags = draft.tags.filter((item) => item !== tag)
    draft.rules = draft.rules.filter(
      (rule) =>
        !(
          rule.name === preset.name &&
          rule.kind === preset.kind &&
          rule.expression === preset.expression &&
          rule.attribute === preset.attribute
        ),
    )
    return
  }
  if (!extractorAllowed(draft.targetType, preset.kind)) return
  draft.tags = [...draft.tags, tag]
  if (!draft.rules.some((rule) => rule.name === tag)) draft.rules.push({ ...preset })
}

function pluginOptions(items: PluginInfo[]) {
  return items.map((item) => ({
    value: item.name,
    label: item.name + (item.implemented ? '' : '（未实现）'),
  }))
}
const requesters = computed(() => plugins.value.filter((item) => item.slot === 'requester'))
const proxies = computed(() => plugins.value.filter((item) => item.slot === 'proxy'))
const notifiers = computed(() => plugins.value.filter((item) => item.slot === 'notifier'))
const requesterInfo = computed(() => requesters.value.find((item) => item.name === draft.requester))
const proxyInfo = computed(() => proxies.value.find((item) => item.name === draft.proxyProvider))
const notifierInfo = computed(() =>
  notifiers.value.find((item) => item.name === draft.notifyProvider),
)

function replaceDraft(next: TaskDraft) {
  Object.assign(draft, next)
}

async function load() {
  error.value = ''
  step.value = 1
  template.value = undefined
  sample.value = undefined
  advanced.value = false
  metricNames.value = []
  if (!editingId.value) {
    replaceDraft(emptyDraft(taskType.value))
    if (monitor.value) draft.schedule = '0 9 * * *'
    const id = route.query.template
    if (monitor.value && typeof id === 'string') {
      loading.value = true
      try {
        const t =
          id === 'bilibili'
            ? bilibili
            : await api<MonitorTemplate>('/debug/templates/' + encodeURIComponent(id))
        template.value = t
        draft.url = t.endpoint
        draft.requester = t.library
        draft.query = [{ key: t.parameter, value: '' }]
        draft.targetType = 'json'
        draft.rules = t.rules.map((r) => ({ ...r, attribute: '' }))
      } catch (e) {
        error.value = String(e)
      } finally {
        loading.value = false
      }
      return
    }
    const imported = takeDebugRequest()
    if (imported) {
      const request = imported.request
      const parsed = splitAddress(request.url, request.query)
      draft.url = parsed.url
      draft.originalSearch = parsed.original
      draft.method = request.method
      draft.headers = Object.entries(request.headers).map(([key, value]) => ({ key, value }))
      draft.cookies = Object.entries(request.cookies).map(([key, value]) => ({ key, value }))
      draft.query = parsed.query
      draft.timeoutSeconds = String(request.timeout_seconds)
      draft.followRedirects = request.follow_redirects
      draft.verifyTls = request.verify_tls
      draft.requester = imported.requester
      Object.assign(draft, requestBodyFields(request))
      draft.enabled = false
      draft.name =
        draft.url === bilibili.endpoint && draft.query.some((r) => r.key === 'vmid')
          ? bilibili.name + ' · ' + draft.query.find((r) => r.key === 'vmid')?.value
          : new URL(draft.url).hostname + ' 监控'
      if (imported.response) {
        useSample(imported.response)
        if (imported.response.outcome === 'success') {
          step.value = 2
          if (draft.targetType === 'json' && draft.rules[0]?.expression !== '$')
            await validateFields()
        }
      }
    }
    return
  }
  loading.value = true
  try {
    const task = await api<Task>(`/tasks/${editingId.value}`)
    if (task.task_type !== taskType.value) {
      error.value = '这条任务属于另一个模块'
      return
    }
    replaceDraft(draftFromTask(task))
    advanced.value = draft.targetType === 'json' && draft.rules.some((r) => r.kind !== 'jsonpath')
    metricNames.value = task.extract_rules
      .filter((r) => r.value_type === 'integer')
      .map((r) => r.name)
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught.message : '任务读取失败'
  } finally {
    loading.value = false
  }
}

watch(
  () => [route.path, route.query.template],
  () => void load(),
  { immediate: true },
)

onMounted(async () => {
  try {
    plugins.value = await api<PluginInfo[]>('/plugins')
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught.message : '插件目录读取失败'
  }
})

async function save() {
  if (saving.value || testing.value || checking.value || loading.value) return
  if (monitor.value && step.value !== 3) {
    await go(step.value + 1)
    return
  }
  splitQuery()
  const payload = payloadFromDraft(taskType.value, draft)
  if (!payload.ok) {
    error.value = payload.message
    return
  }
  if (taskType.value === 'load_test' && draft.enabled) {
    const accepted = await ui.confirm({
      title: '保存压力测试',
      message: '任务启用后，调度器会按计划向目标发送压测流量。确认保存？',
      confirmLabel: '保存并启用',
      tone: 'primary',
    })
    if (!accepted) return
  }
  saving.value = true
  error.value = ''
  try {
    const saved = editingId.value
      ? await api<Task>(`/tasks/${editingId.value}`, {
          method: 'PUT',
          body: JSON.stringify(payload.body),
        })
      : await api<Task>('/tasks', { method: 'POST', body: JSON.stringify(payload.body) })
    ui.flash(editingId.value ? '任务已保存' : '任务已创建')
    metricNames.value = saved.extract_rules
      .filter((r) => r.value_type === 'integer')
      .map((r) => r.name)
    if (!editingId.value) await router.replace(`${taskListPath(taskType.value)}/${saved.id}`)
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught.message : '保存失败'
  } finally {
    saving.value = false
  }
}

async function runNow() {
  if (!editingId.value) return
  if (taskType.value === 'load_test') {
    const accepted = await ui.confirm({
      title: '开始压力测试',
      message: '立即运行会向目标发送多批请求。确认开始？',
      confirmLabel: '开始压测',
      tone: 'primary',
    })
    if (!accepted) return
  }
  saving.value = true
  try {
    const result = await api<Run>(`/tasks/${editingId.value}/run`, { method: 'POST' })
    if (!result.log_retained) {
      chartRevision.value++
      ui.flash(result.summary + ' · 正常运行，按设置未保存日志')
      return
    }
    await router.push(`/runs/${result.id}`)
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught.message : '运行失败'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <ModulePageShell
    :title="route.meta.title"
    :description="
      monitor ? '确认请求，选择需要记录的字段，再设置采集频率。' : route.meta.description
    "
    :icon="current.icon"
    :accent="current.accent"
  >
    <template #actions>
      <RouterLink
        v-if="monitor && !editingId && step === 1"
        class="btn-ghost"
        to="/pages/templates"
      >
        <LayoutTemplate :size="15" />{{ template ? '更换模板' : '从模板创建' }}
      </RouterLink>
      <RouterLink
        v-if="editingId"
        class="btn-ghost"
        :to="{ path: '/runs', query: { task_id: editingId } }"
        >运行日志</RouterLink
      >
      <button v-if="editingId" class="btn-ghost" type="button" :disabled="saving" @click="runNow">
        <Play :size="16" />
        立即运行
      </button>
      <button
        v-if="!monitor"
        class="btn-primary"
        type="button"
        :disabled="saving || loading"
        @click="save"
      >
        {{ saving ? '保存中…' : '保存' }}
      </button>
    </template>
    <p v-if="error" class="banner banner-danger" role="alert">{{ error }}</p>
    <MetricCharts
      v-if="editingId && metricNames.length"
      :id="editingId"
      :key="chartRevision"
      :names="metricNames"
    />
    <form v-if="!loading" class="stack workflow" novalidate @submit.prevent="save">
      <nav v-if="monitor" class="steps" aria-label="监控步骤">
        <button
          v-for="(label, i) in ['确认请求', '提取字段', '设置计划']"
          :key="label"
          type="button"
          :disabled="checking || testing || saving"
          :aria-current="step === i + 1 ? 'step' : undefined"
          @click="go(i + 1)"
        >
          <b>{{ i + 1 }}</b
          >{{ label }}
        </button>
      </nav>
      <nav v-else class="workflow-nav" aria-label="任务配置步骤">
        <a href="#schedule">调度</a>
        <a href="#request">请求</a>
        <a v-if="taskType !== 'load_test'" href="#target">检测对象</a>
        <a v-if="taskType === 'api_check'" href="#assertions">断言</a>
        <a v-if="taskType === 'load_test'" href="#load">压测参数</a>
        <a href="#notify">通知</a>
      </nav>
      <section v-if="monitor && step === 3" class="card form-card">
        <div class="toolbar">
          <strong>{{ draft.method }}</strong
          ><code style="overflow-wrap: anywhere">{{ draft.url }}</code>
        </div>
        <div class="toolbar">
          <span v-for="(rule, i) in draft.rules" :key="i" class="badge" data-tone="cyan"
            >{{ rule.name }} ·
            {{ preview[i]?.value ?? (rule.value_type === 'integer' ? '整数' : '文本') }}</span
          >
        </div>
      </section>
      <SchedulePanel v-if="!monitor || step === 3" :draft="draft" :monitor="monitor" />

      <section v-if="monitor && step === 1 && template" class="card form-card">
        <h2>{{ template.name }}</h2>
        <p class="hint">
          GET {{ template.endpoint }} · 默认每天 09:00（北京时间） ·
          {{ template.rules.map((r) => r.name).join('、') }}
        </p>
        <label class="field"
          >{{ template.label
          }}<input v-model="draft.query[0].value" :placeholder="'输入' + template.label" required
        /></label>
        <p class="hint">
          只会将填写的值作为 {{ template.parameter }} 发送至上面的地址，保存前不会创建任务。
        </p>
      </section>
      <section
        v-if="!monitor || (step === 1 && !template)"
        id="request"
        class="card form-card workflow-step"
      >
        <h2>请求配置</h2>
        <div class="grid-2">
          <label class="field">
            方法
            <AppSelect v-model="draft.method" :options="HTTP_METHODS" />
          </label>
          <label class="field"
            >超时（秒）<input v-model="draft.timeoutSeconds" inputmode="decimal"
          /></label>
        </div>
        <label class="field"
          >地址<input
            v-model="draft.url"
            type="url"
            placeholder="https://example.com"
            required
            @change="splitQuery"
        /></label>
        <details class="details" :open="draft.query.length > 0">
          <summary>查询参数 Params · {{ draft.query.length }}</summary>
          <PairEditor
            v-model="draft.query"
            key-placeholder="参数"
            value-placeholder="值"
            add-label="添加查询参数"
          />
        </details>
        <label class="check"
          ><input v-model="draft.followRedirects" type="checkbox" /><span>跟随重定向</span></label
        >
        <label class="check"
          ><input v-model="draft.verifyTls" type="checkbox" /><span>校验 TLS 证书</span></label
        >
        <details class="details">
          <summary>请求头与 Cookie</summary>
          <div class="stack" style="margin-top: 12px">
            <PairEditor
              v-model="draft.headers"
              key-placeholder="Header"
              value-placeholder="值"
              add-label="添加请求头"
            />

            <PairEditor
              v-model="draft.cookies"
              key-placeholder="Cookie"
              value-placeholder="值"
              add-label="添加 Cookie"
            />
          </div>
        </details>
        <label class="field">
          正文
          <AppSelect
            v-model="draft.bodyMode"
            :options="[
              { value: 'none', label: '无' },
              { value: 'json', label: 'JSON' },
              { value: 'form', label: '表单' },
              { value: 'raw', label: '原文' },
            ]"
          />
        </label>
        <label v-if="draft.bodyMode === 'json'" class="field"
          >JSON<textarea v-model="draft.jsonText" />
        </label>
        <PairEditor
          v-else-if="draft.bodyMode === 'form'"
          v-model="draft.formPairs"
          key-placeholder="字段"
          value-placeholder="值"
          add-label="添加字段"
        />
        <label v-else-if="draft.bodyMode === 'raw'" class="field"
          >原文<textarea v-model="draft.rawBody" />
        </label>
      </section>

      <details
        v-if="!monitor || (step === 1 && !template)"
        :open="!monitor"
        class="card form-card workflow-step"
      >
        <summary>请求器与代理 · {{ draft.requester }} / {{ draft.proxyProvider }}</summary>
        <div class="grid-2">
          <label class="field">
            请求器
            <AppSelect v-model="draft.requester" :options="pluginOptions(requesters)" />
          </label>
          <label class="field">
            代理
            <AppSelect v-model="draft.proxyProvider" :options="pluginOptions(proxies)" />
          </label>
        </div>
        <p v-if="requesterInfo" class="hint">{{ requesterInfo.description }}</p>
        <p v-if="proxyInfo" class="hint">{{ proxyInfo.description }}</p>
        <template v-if="draft.proxyProvider === 'static'">
          <label class="field">
            填写方式
            <AppSelect
              v-model="draft.proxyInputMode"
              :options="[
                { value: 'fields', label: '协议、服务器和端口' },
                { value: 'url', label: 'URL' },
              ]"
            />
          </label>
          <template v-if="draft.proxyInputMode === 'fields'">
            <div class="grid-2">
              <label class="field">
                协议
                <AppSelect v-model="draft.proxyScheme" :options="PROXY_SCHEMES" />
              </label>
              <label class="field">
                端口
                <input v-model="draft.proxyPort" inputmode="numeric" placeholder="1080" />
              </label>
            </div>
            <label class="field">
              服务器
              <input v-model="draft.proxyServer" placeholder="127.0.0.1" autocomplete="off" />
            </label>
            <div class="grid-2">
              <label class="field">
                用户名
                <input v-model="draft.proxyUsername" autocomplete="off" />
              </label>
              <label class="field">
                密码
                <input v-model="draft.proxyPassword" type="password" autocomplete="new-password" />
              </label>
            </div>
            <p class="hint">
              协议为 http、https、socks5 或 socks5h。socks5 在本机解析域名，socks5h
              由代理服务器解析。用户名和密码可以留空。
            </p>
          </template>
          <label v-else class="field">
            代理 URL
            <input v-model="draft.proxyUrl" placeholder="socks5://127.0.0.1:1080" />
          </label>
        </template>
        <label v-else-if="draft.proxyProvider === 'rotating'" class="field">
          代理列表，每行一个
          <textarea v-model="draft.proxyUrls" placeholder="socks5://127.0.0.1:1080" />
          <span>每行一个 http、https、socks5 或 socks5h URL。</span>
        </label>
        <label v-else-if="draft.proxyProvider === 'pool_api'" class="field"
          >代理池地址<input v-model="draft.proxyEndpoint" placeholder="http://pool.internal/lease"
        /></label>
      </details>
      <section v-if="monitor && step < 3" class="card form-card">
        <div class="toolbar">
          <button
            type="button"
            class="btn-ghost"
            :disabled="testing || checking"
            @click="testRequest"
          >
            {{ testing ? '请求中…' : sample ? '重新试跑' : template ? '试跑并提取' : '试跑请求' }}
          </button>
          <span v-if="sample" class="hint"
            >{{ sample.requester }} · HTTP {{ sample.status_code ?? '—' }} ·
            {{ sample.latency_ms }} ms {{ sample.body_truncated ? ' · 正文已截断' : '' }}</span
          >
          <span v-else class="hint">试跑后可从响应中直接选择字段。</span>
        </div>
        <details v-if="sample" :open="step === 1">
          <summary>查看响应正文</summary>
          <pre class="pre mono">{{ formattedBody(sample.body) }}</pre>
        </details>
      </section>
      <section
        v-if="taskType !== 'load_test' && (!monitor || step === 2)"
        id="target"
        class="card form-card workflow-step"
      >
        <div class="target-head">
          <label class="field response-kind">
            响应类型
            <AppSelect
              v-model="draft.targetType"
              :options="[
                { value: 'auto', label: '自动 / 混合提取' },
                { value: 'html', label: 'HTML 网页' },
                { value: 'json', label: 'JSON 接口' },
                { value: 'text', label: '纯文本' },
              ]"
              @change="changeType"
            />
          </label>
          <button
            v-if="monitor && draft.targetType === 'json'"
            type="button"
            class="btn-ghost"
            :disabled="draft.rules.some((r) => r.kind !== 'jsonpath')"
            :aria-pressed="advanced"
            @click="advanced = !advanced"
          >
            <SlidersHorizontal :size="14" />{{ advanced ? '返回字段选择' : '高级提取' }}
          </button>
        </div>
        <p v-if="!monitor && draft.targetType === 'json'" class="hint">
          检查响应是否为合法 JSON，可用 JSONPath 选择整个响应或指定字段。
        </p>
        <p v-else-if="draft.targetType === 'html'" class="hint">
          可选 CSS、XPath、正则或 HTML 转 Markdown，选择正文区域能减少导航和页脚的干扰。
        </p>
      </section>

      <section v-if="monitor && step === 2" id="extract" class="card form-card workflow-step">
        <JsonFields
          v-if="jsonMode"
          v-model="draft.rules"
          :body="sample?.body ?? ''"
          :preview="preview"
          :busy="checking"
          @preview="validateFields"
        />
        <template v-else>
          <h2>提取与转换</h2>
          <p class="hint">只比较这些字段。空提取会记为「内容为空」，不会覆盖上一份快照。</p>
          <p class="hint">
            过滤器和内置函数每次结果相同，可选函数：{{
              CLEAN_FUNCTIONS.join('、')
            }}。模型清洗可选，没有配置清洗地址时会失败。
          </p>
          <div class="tag-row" role="group" aria-label="预设标签">
            <button
              v-for="tag in PRESET_TAGS.filter((tag) =>
                extractorAllowed(draft.targetType, PRESET_RULES[tag].kind),
              )"
              :key="tag"
              class="btn-ghost"
              type="button"
              :aria-pressed="draft.tags.includes(tag)"
              @click="togglePreset(tag)"
            >
              {{ tag }}
            </button>
          </div>
          <p v-if="draft.rules.some((rule) => rule.kind === 'markdown')" class="hint">
            Markdown 使用 CSS 元素选择器，图片保留为 ![描述](图片地址)，链接保留为 [文字](地址)。
            相对地址会根据实际页面地址补全。
          </p>
          <button
            class="btn-ghost"
            type="button"
            @click="draft.rules = [defaultRule(draft.targetType)]"
          >
            使用整个{{
              draft.targetType === 'json' ? ' JSON' : draft.targetType === 'text' ? '正文' : '页面'
            }}的常用规则
          </button>
          <div v-for="(rule, index) in draft.rules" :key="index" class="rule-grid">
            <input v-model="rule.name" placeholder="字段名" aria-label="字段名" />
            <AppSelect
              v-model="rule.kind"
              aria-label="提取方式"
              :options="
                EXTRACTOR_KINDS.filter((k) => extractorAllowed(draft.targetType, k)).map((k) => ({
                  value: k,
                  label: EXTRACTOR_LABEL[k],
                }))
              "
              @change="rule.attribute = ''"
            />
            <input
              v-model="rule.expression"
              :placeholder="expressionPlaceholder(rule.kind)"
              aria-label="表达式"
            />
            <input
              v-model="rule.attribute"
              :disabled="NO_ATTRIBUTE.has(rule.kind)"
              :placeholder="NO_ATTRIBUTE.has(rule.kind) ? '不使用属性' : '属性，可空'"
              aria-label="属性"
            />
            <AppSelect
              v-model="rule.value_type"
              placeholder="文本"
              aria-label="字段类型"
              :options="[
                { value: 'text', label: '文本' },
                { value: 'integer', label: '整数' },
              ]"
            />
            <button class="btn-ghost" type="button" @click="draft.rules.splice(index, 1)">
              删除
            </button>
          </div>
          <button
            class="btn-ghost"
            type="button"
            @click="draft.rules.push({ ...defaultRule(draft.targetType), name: '' })"
          >
            添加字段
          </button>
        </template>
      </section>
      <ShareTemplate v-if="monitor && step === 3 && canShare" :draft="draft" />
      <details v-if="monitor && step === 3" id="compare" class="card form-card workflow-step">
        <summary>版本对比 · {{ draft.compareEnabled ? '已开启' : '已关闭' }}</summary>
        <label class="check">
          <input v-model="draft.compareEnabled" type="checkbox" />
          <span>与上一份成功快照自动对比</span>
        </label>
        <p class="hint">
          自动对比沿用最近一次成功快照。运行详情里可以对比仍保留的历史版本。
          新增为绿色，删除为红色，修改为黄色。
        </p>
        <RouterLink v-if="editingId" class="btn-ghost" :to="`/runs?task_id=${editingId}`"
          >查看历史版本</RouterLink
        >
      </details>

      <section v-if="taskType === 'api_check'" id="assertions" class="card form-card workflow-step">
        <h2>断言</h2>
        <p class="hint">
          期望状态码可以让 404 这类响应通过。没有断言时，空的成功响应会记为内容为空。
        </p>
        <div v-for="(item, index) in draft.assertions" :key="index" class="rule-grid">
          <AppSelect v-model="item.kind" aria-label="断言类型" :options="ASSERTION_KINDS" />
          <input v-model="item.expected" placeholder="期望值" aria-label="期望值" />
          <input v-model="item.path" placeholder="path，状态码可空" aria-label="path" />
          <button class="btn-ghost" type="button" @click="draft.assertions.splice(index, 1)">
            删除
          </button>
        </div>
        <button
          class="btn-ghost"
          type="button"
          @click="draft.assertions.push({ kind: 'status', expected: '200', path: '' })"
        >
          添加断言
        </button>
      </section>

      <section v-if="taskType === 'load_test'" id="load" class="card form-card workflow-step">
        <h2>压测参数</h2>
        <div class="grid-2">
          <label class="field"
            >并发（1–50）<input v-model="draft.concurrency" inputmode="numeric"
          /></label>
          <label class="field"
            >QPS，可空（≤100）<input v-model="draft.qps" inputmode="decimal"
          /></label>
          <label class="field"
            >持续秒数，可空（≤60）<input v-model="draft.durationSeconds" inputmode="decimal"
          /></label>
          <label class="field"
            >请求次数，可空（≤200）<input v-model="draft.requestCount" inputmode="numeric"
          /></label>
        </div>
        <p class="hint">
          持续时间和请求次数都留空时，抓取器使用默认的 10 次。单次压测最多 200 个请求。
        </p>
      </section>

      <details
        v-if="!monitor || step === 3"
        id="notify"
        :open="!monitor"
        class="card form-card workflow-step"
      >
        <summary>
          通知 ·
          {{
            draft.notifyEnabled
              ? draft.notifyProvider === 'none'
                ? '站内通知'
                : draft.notifyProvider
              : '已关闭'
          }}
        </summary>
        <label class="check">
          <input v-model="draft.notifyEnabled" type="checkbox" />
          <span>启用站内与外部通知</span>
        </label>
        <div v-if="draft.notifyEnabled" class="stack">
          <label class="field">
            外部通道
            <AppSelect v-model="draft.notifyProvider" :options="pluginOptions(notifiers)" />
          </label>
          <p v-if="notifierInfo" class="hint">{{ notifierInfo.description }} 站内通知仍会写入。</p>
          <label v-if="draft.notifyProvider === 'webhook'" class="field"
            >Webhook URL<input v-model="draft.webhookUrl" type="url"
          /></label>
          <div class="toolbar">
            <label class="check"
              ><input v-model="draft.notifyOn.change" type="checkbox" /><span>变化</span></label
            >
            <label class="check"
              ><input v-model="draft.notifyOn.failure" type="checkbox" /><span>失败</span></label
            >
            <label class="check"
              ><input v-model="draft.notifyOn.block" type="checkbox" /><span>拦截</span></label
            >
          </div>
        </div>
      </details>
      <div v-if="monitor" class="toolbar steps-footer">
        <button
          v-if="step > 1"
          type="button"
          class="btn-ghost"
          :disabled="saving || testing || checking"
          @click="go(step - 1)"
        >
          上一步
        </button>
        <span v-if="step === 3 && !draft.enabled" class="hint">当前只保存，启用后才会定时运行</span>
        <button
          v-if="step !== 1 || !template"
          class="btn-primary"
          type="submit"
          :disabled="saving || testing || checking"
        >
          {{
            step === 1
              ? '下一步 · 提取字段'
              : step === 2
                ? '下一步 · 设置计划'
                : saving
                  ? '保存中…'
                  : draft.enabled
                    ? '保存并启用'
                    : '仅保存任务'
          }}
        </button>
      </div>
    </form>
  </ModulePageShell>
</template>

<style scoped>
.workflow .form-card {
  padding: 18px;
  gap: 14px;
}
.target-head,
.response-kind {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}
.target-head {
  justify-content: space-between;
}
.response-kind {
  font-weight: 600;
}
.response-kind :deep(.sw-select) {
  width: 190px;
}
.workflow-step .btn-ghost {
  align-self: flex-start;
}
#request :deep(.stack > .btn-ghost) {
  align-self: start;
}
@media (max-width: 640px) {
  .workflow .form-card {
    padding: 13px;
  }
  .response-kind :deep(.sw-select) {
    width: 160px;
  }
}

.steps {
  display: grid;
  gap: 6px;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  border: 1px solid var(--sw-border);
  padding: 5px;
  background: var(--sw-panel);
  border-radius: 12px;
}
.steps button {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 8px;
  font-weight: 600;
  color: var(--sw-muted);
  border-radius: 8px;
  padding: 8px 2px;
}
.steps b {
  display: grid;
  place-items: center;
  border-radius: 50%;
  width: 22px;
  height: 22px;
  background: var(--sw-canvas);
  font-size: 12px;
}
.steps [aria-current] {
  background: color-mix(in srgb, var(--sw-cyan) 12%, transparent);
  color: var(--sw-ink);
}
.steps [aria-current] b {
  background: var(--sw-button-gradient);
  color: white;
}
.steps-footer {
  padding-right: 62px;
  padding-bottom: 12px;
  justify-content: flex-end;
}
summary {
  cursor: pointer;
  font-weight: 600;
  font-size: 13px;
  overflow-wrap: anywhere;
}
details[open] > summary {
  margin-bottom: 10px;
}
.rule-grid {
  grid-template-columns: minmax(90px, 1fr) 130px minmax(120px, 2fr) minmax(88px, 1fr) 84px auto;
}
.rule-grid > * {
  min-width: 0;
}
@media (max-width: 1080px) {
  .rule-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@media (max-width: 640px) {
  .steps button {
    flex-direction: column;
    font-size: 12px;
  }
  .rule-grid {
    grid-template-columns: 1fr;
  }
}
</style>
