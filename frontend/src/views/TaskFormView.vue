<script setup lang="ts">
import { VBtn } from 'vuetify/components/VBtn'
import { VCheckboxBtn } from 'vuetify/components/VCheckbox'
import { VTextField } from 'vuetify/components/VTextField'
import { VTextarea } from 'vuetify/components/VTextarea'
import AppSelect from '@/components/common/AppSelect.vue'
import RequestTransport from '@/components/common/RequestTransport.vue'
import SchedulePanel from '@/components/common/SchedulePanel.vue'
import JsonFields from '@/components/common/JsonFields.vue'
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
import { ArrowLeft, LayoutTemplate, Play, SlidersHorizontal } from '@lucide/vue'
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ModulePageShell from '@/components/common/ModulePageShell.vue'
import PairEditor from '@/components/common/PairEditor.vue'
import { ApiError, api, renameTask, withQuery } from '@/lib/client'
import { suggestedName, taskNameError } from '@/lib/taskName'
import { takeDebugRequest } from '@/lib/debugTransfer'
import {
  ASSERTION_KINDS,
  CLEAN_FUNCTIONS,
  EXTRACTOR_KINDS,
  EXTRACTOR_LABEL,
  HTTP_METHODS,
  PRESET_TAGS,
  taskDetailPath,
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
  pluginOptions,
  type TaskDraft,
} from '@/lib/taskDraft'
import { displayZone, zoneLabel } from '@/lib/timezone'
import { useUiStore } from '@/stores/ui'
import type { PluginInfo, PresetTag, Run, Task, TaskType } from '@/types/api'

const NO_ATTRIBUTE = new Set(['markdown', 'filter', 'python', 'ai'])

const route = useRoute()
const router = useRouter()
const ui = useUiStore()
const plugins = ref<PluginInfo[]>([])
const loading = ref(false)
const saving = ref(false)
const savingName = ref(false)
const error = ref('')
const savedName = ref('')
const nameError = ref('')
const loadedId = ref('')
let lastSuggestion = ''
let loadVersion = 0
const taskType = computed(() => route.meta.taskType as TaskType)
const editingId = computed(() => (typeof route.params.id === 'string' ? route.params.id : ''))
const current = computed(() => moduleById(route.meta.module))
const draft = reactive<TaskDraft>(emptyDraft('page_change'))

const ready = computed(() => !loading.value && loadedId.value === editingId.value)
const nameChanged = computed(() => draft.name.trim() !== savedName.value)
const invalidName = computed(() => taskNameError(draft.name))
const canRename = computed(
  () =>
    editingId.value &&
    ready.value &&
    nameChanged.value &&
    !invalidName.value &&
    !saving.value &&
    !savingName.value,
)

function suggestName(value: string) {
  if (editingId.value) return
  const next = suggestedName(draft.name, lastSuggestion, value)
  if (next !== draft.name) {
    draft.name = next
    lastSuggestion = next
  }
}

// Late account data can supply a default, but must never move an existing Cron.
watch(displayZone, (zone, old) => {
  if (!editingId.value && draft.scheduleTimezone === old) draft.scheduleTimezone = zone
})

const monitor = computed(() => taskType.value === 'page_change')
const collectNow = ref(true)
const runOnCreate = computed(
  () => monitor.value && !editingId.value && draft.enabled && collectNow.value,
)
watch(
  () => draft.method,
  (method) => {
    collectNow.value = method === 'GET' || method === 'HEAD'
  },
)
const step = ref(1)
const sample = ref<FetchEnvelope>()
const testing = ref(false)
const checking = ref(false)
const template = ref<MonitorTemplate>()
const advanced = ref(false)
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
    suggestName(template.value.name + ' · ' + value)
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
    if (!template.value && !draft.name.trim()) suggestName(new URL(draft.url).hostname + ' 监控')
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

const notifiers = computed(() => plugins.value.filter((item) => item.slot === 'notifier'))
const notifierInfo = computed(() =>
  notifiers.value.find((item) => item.name === draft.notifyProvider),
)

function replaceDraft(next: TaskDraft) {
  Object.assign(draft, next)
}

async function load() {
  const version = ++loadVersion
  loadedId.value = ''
  savedName.value = ''
  nameError.value = ''
  savingName.value = false
  lastSuggestion = ''
  loading.value = false
  collectNow.value = true
  error.value = ''
  step.value = 1
  template.value = undefined
  sample.value = undefined
  advanced.value = false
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
        if (version !== loadVersion) return
        template.value = t
        draft.url = t.endpoint
        draft.requester = t.library
        draft.query = [{ key: t.parameter, value: '' }]
        draft.targetType = 'json'
        draft.rules = t.rules.map((r) => ({ ...r, attribute: '' }))
      } catch (e) {
        if (version === loadVersion) error.value = String(e)
      } finally {
        if (version === loadVersion) loading.value = false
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
      suggestName(
        draft.url === bilibili.endpoint && draft.query.some((r) => r.key === 'vmid')
          ? bilibili.name + ' · ' + draft.query.find((r) => r.key === 'vmid')?.value
          : new URL(draft.url).hostname + ' 监控',
      )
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
    if (version !== loadVersion) return
    if (task.task_type !== taskType.value) {
      error.value = '这条任务属于另一个模块'
      return
    }
    replaceDraft(draftFromTask(task))
    loadedId.value = task.id
    savedName.value = task.name
    advanced.value = draft.targetType === 'json' && draft.rules.some((r) => r.kind !== 'jsonpath')
  } catch (caught) {
    if (version === loadVersion)
      error.value = caught instanceof ApiError ? caught.message : '任务读取失败'
  } finally {
    if (version === loadVersion) loading.value = false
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

function returnToDetail(type: TaskType, id: string) {
  const path = taskDetailPath(type, id)
  if (router.options.history.state.back === path) return router.back()
  return router.replace(path)
}

async function save() {
  if (saving.value || savingName.value || testing.value || checking.value || !ready.value) return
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
      : await api<Task>(withQuery('/tasks', { run_on_create: runOnCreate.value || undefined }), {
          method: 'POST',
          body: JSON.stringify(payload.body),
        })
    ui.flash(
      editingId.value ? '任务已保存' : saved.running ? '任务已创建，首次采集已启动' : '任务已创建',
    )
    savedName.value = saved.name
    await returnToDetail(saved.task_type, saved.id)
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught.message : '保存失败'
  } finally {
    saving.value = false
  }
}

async function saveName() {
  if (!canRename.value) return
  const version = loadVersion
  savingName.value = true
  nameError.value = ''
  try {
    const saved = await renameTask(editingId.value, draft.name)
    if (version !== loadVersion) return
    draft.name = saved.name
    savedName.value = saved.name
    ui.flash('任务名称已保存')
  } catch (caught) {
    if (version === loadVersion)
      nameError.value = caught instanceof ApiError ? caught.message : '名称保存失败，请重试'
  } finally {
    if (version === loadVersion) savingName.value = false
  }
}

function nameKeydown(event: KeyboardEvent) {
  if (event.isComposing || !editingId.value) return
  if (event.key === 'Enter') {
    event.preventDefault()
    void saveName()
  } else if (event.key === 'Escape' && !savingName.value) {
    draft.name = savedName.value
    nameError.value = ''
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
      <VBtn v-if="editingId" variant="text" @click="returnToDetail(taskType, editingId)">
        <ArrowLeft :size="15" />返回详情
      </VBtn>
      <VBtn v-if="monitor && !editingId && step === 1" to="/pages/templates">
        <LayoutTemplate :size="15" />{{ template ? '更换模板' : '从模板创建' }}
      </VBtn>
      <VBtn v-if="editingId" :to="{ path: '/runs', query: { task_id: editingId } }">运行日志</VBtn>
      <VBtn
        v-if="editingId"
        type="button"
        :disabled="saving || savingName || !ready"
        @click="runNow"
      >
        <Play :size="16" />
        立即运行
      </VBtn>
      <VBtn
        v-if="!monitor"
        color="primary"
        variant="flat"
        type="button"
        :disabled="saving || savingName || !ready"
        @click="save"
      >
        {{ saving ? '保存中…' : '保存' }}
      </VBtn>
    </template>
    <p v-if="error" class="banner banner-danger" role="alert">{{ error }}</p>
    <VBtn v-if="editingId && !ready && !loading" class="self-start" @click="load">重新加载</VBtn>
    <form v-if="ready" class="stack workflow" novalidate @submit.prevent="save">
      <div
        class="card flex flex-col gap-2 p-3 sm:flex-row sm:items-baseline sm:gap-4 sm:px-5 sm:py-4"
      >
        <label for="task-name" class="shrink-0 text-sm font-semibold">任务名称</label>
        <div class="flex min-w-0 flex-1 items-start gap-2 sm:gap-3">
          <VTextField
            id="task-name"
            v-model="draft.name"
            aria-label="任务名称"
            class="min-w-0 flex-1"
            required
            autocomplete="off"
            :readonly="savingName || saving"
            :error-messages="(editingId || draft.name ? invalidName : '') || nameError"
            :placeholder="
              monitor && !editingId && step === 1 ? '可留空，下一步自动生成名称' : '输入任务名称'
            "
            @keydown="nameKeydown"
            @update:model-value="nameError = ''"
          />
          <VBtn
            v-if="editingId"
            type="button"
            height="40"
            color="primary"
            :variant="nameChanged ? 'flat' : 'tonal'"
            :disabled="!canRename"
            :loading="savingName"
            @click="saveName"
            >保存名称</VBtn
          >
        </div>
      </div>
      <nav v-if="monitor" class="steps" aria-label="监控步骤">
        <VBtn
          v-for="(label, i) in ['确认请求', '提取字段', '设置计划']"
          :key="label"
          :variant="step === i + 1 ? 'tonal' : 'text'"
          :color="step === i + 1 ? 'primary' : undefined"
          type="button"
          :disabled="checking || testing || saving"
          :aria-current="step === i + 1 ? 'step' : undefined"
          @click="go(i + 1)"
        >
          <b>{{ i + 1 }}</b
          >{{ label }}
        </VBtn>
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
      <SchedulePanel v-if="!monitor || step === 3" :draft="draft" :monitor="monitor">
        <VCheckboxBtn
          v-if="monitor && !editingId"
          v-model="collectNow"
          label="创建后立即采集一次"
        />
      </SchedulePanel>

      <section v-if="monitor && step === 1 && template" class="card form-card">
        <h2>{{ template.name }}</h2>
        <p class="hint">
          GET {{ template.endpoint }} · 默认每天 09:00 · {{ zoneLabel(draft.scheduleTimezone) }} ·
          {{ template.rules.map((r) => r.name).join('、') }}
        </p>
        <label class="field"
          >{{ template.label
          }}<VTextField
            v-model="draft.query[0].value"
            :placeholder="'输入' + template.label"
            required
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
            <AppSelect v-model="draft.method" aria-label="请求方法" :options="HTTP_METHODS" />
          </label>
          <label class="field"
            >超时（秒）<VTextField v-model="draft.timeoutSeconds" inputmode="decimal"
          /></label>
        </div>
        <label class="field"
          >地址<VTextField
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
        <div class="flex flex-wrap gap-x-5">
          <VCheckboxBtn v-model="draft.followRedirects" label="跟随重定向" />
          <VCheckboxBtn v-model="draft.verifyTls" label="校验 TLS 证书" />
        </div>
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
            aria-label="请求正文类型"
            :options="[
              { value: 'none', label: '无' },
              { value: 'json', label: 'JSON' },
              { value: 'form', label: '表单' },
              { value: 'raw', label: '原文' },
            ]"
          />
        </label>
        <label v-if="draft.bodyMode === 'json'" class="field"
          >JSON<VTextarea v-model="draft.jsonText" />
        </label>
        <PairEditor
          v-else-if="draft.bodyMode === 'form'"
          v-model="draft.formPairs"
          key-placeholder="字段"
          value-placeholder="值"
          add-label="添加字段"
        />
        <label v-else-if="draft.bodyMode === 'raw'" class="field"
          >原文<VTextarea v-model="draft.rawBody" />
        </label>
      </section>

      <RequestTransport
        v-if="!monitor || (step === 1 && !template)"
        :draft="draft"
        :plugins="plugins"
        :expanded="!monitor"
      />
      <section v-if="monitor && step < 3" class="card form-card">
        <div class="toolbar">
          <VBtn type="button" :disabled="testing || checking" @click="testRequest">
            {{ testing ? '请求中…' : sample ? '重新试跑' : template ? '试跑并提取' : '试跑请求' }}
          </VBtn>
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
              aria-label="响应类型"
              :options="[
                { value: 'auto', label: '自动 / 混合提取' },
                { value: 'html', label: 'HTML 网页' },
                { value: 'json', label: 'JSON 接口' },
                { value: 'text', label: '纯文本' },
              ]"
              @change="changeType"
            />
          </label>
          <VBtn
            v-if="monitor && draft.targetType === 'json'"
            type="button"
            :disabled="draft.rules.some((r) => r.kind !== 'jsonpath')"
            :aria-pressed="advanced"
            @click="advanced = !advanced"
          >
            <SlidersHorizontal :size="14" />{{ advanced ? '返回字段选择' : '高级提取' }}
          </VBtn>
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
            <VBtn
              v-for="tag in PRESET_TAGS.filter((tag) =>
                extractorAllowed(draft.targetType, PRESET_RULES[tag].kind),
              )"
              :key="tag"
              type="button"
              :aria-pressed="draft.tags.includes(tag)"
              @click="togglePreset(tag)"
            >
              {{ tag }}
            </VBtn>
          </div>
          <p v-if="draft.rules.some((rule) => rule.kind === 'markdown')" class="hint">
            Markdown 使用 CSS 元素选择器，图片保留为 ![描述](图片地址)，链接保留为 [文字](地址)。
            相对地址会根据实际页面地址补全。
          </p>
          <VBtn type="button" @click="draft.rules = [defaultRule(draft.targetType)]">
            使用整个{{
              draft.targetType === 'json' ? ' JSON' : draft.targetType === 'text' ? '正文' : '页面'
            }}的常用规则
          </VBtn>
          <div v-for="(rule, index) in draft.rules" :key="index" class="rule-grid">
            <VTextField v-model="rule.name" placeholder="字段名" aria-label="字段名" />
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
            <VTextField
              v-model="rule.expression"
              :placeholder="expressionPlaceholder(rule.kind)"
              aria-label="表达式"
            />
            <VTextField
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
            <VBtn type="button" @click="draft.rules.splice(index, 1)"> 删除 </VBtn>
          </div>
          <VBtn
            type="button"
            @click="draft.rules.push({ ...defaultRule(draft.targetType), name: '' })"
          >
            添加字段
          </VBtn>
        </template>
      </section>
      <ShareTemplate v-if="monitor && step === 3 && canShare" :draft="draft" />
      <details v-if="monitor && step === 3" id="compare" class="card form-card workflow-step">
        <summary>版本对比 · {{ draft.compareEnabled ? '已开启' : '已关闭' }}</summary>
        <VCheckboxBtn v-model="draft.compareEnabled" label="与上一份成功快照自动对比" />
        <p class="hint">
          自动对比沿用最近一次成功快照。运行详情里可以对比仍保留的历史版本。
          新增为绿色，删除为红色，修改为黄色。
        </p>
        <VBtn v-if="editingId" :to="`/runs?task_id=${editingId}`">查看历史版本</VBtn>
      </details>

      <section v-if="taskType === 'api_check'" id="assertions" class="card form-card workflow-step">
        <h2>断言</h2>
        <p class="hint">
          期望状态码可以让 404 这类响应通过。没有断言时，空的成功响应会记为内容为空。
        </p>
        <div v-for="(item, index) in draft.assertions" :key="index" class="rule-grid">
          <AppSelect v-model="item.kind" aria-label="断言类型" :options="ASSERTION_KINDS" />
          <VTextField v-model="item.expected" placeholder="期望值" aria-label="期望值" />
          <VTextField v-model="item.path" placeholder="path，状态码可空" aria-label="path" />
          <VBtn type="button" @click="draft.assertions.splice(index, 1)"> 删除 </VBtn>
        </div>
        <VBtn
          class="self-start"
          type="button"
          @click="draft.assertions.push({ kind: 'status', expected: '200', path: '' })"
        >
          添加断言
        </VBtn>
      </section>

      <section v-if="taskType === 'load_test'" id="load" class="card form-card workflow-step">
        <h2>压测参数</h2>
        <div class="grid-2">
          <label class="field"
            >并发（1–50）<VTextField v-model="draft.concurrency" inputmode="numeric"
          /></label>
          <label class="field"
            >QPS，可空（≤100）<VTextField v-model="draft.qps" inputmode="decimal"
          /></label>
          <label class="field"
            >持续秒数，可空（≤60）<VTextField v-model="draft.durationSeconds" inputmode="decimal"
          /></label>
          <label class="field"
            >请求次数，可空（≤200）<VTextField v-model="draft.requestCount" inputmode="numeric"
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
        <VCheckboxBtn v-model="draft.notifyEnabled" label="启用站内与外部通知" />
        <div v-if="draft.notifyEnabled" class="stack">
          <label class="field">
            外部通道
            <AppSelect
              v-model="draft.notifyProvider"
              aria-label="通知方式"
              :options="pluginOptions(notifiers)"
            />
          </label>
          <p v-if="notifierInfo" class="hint">{{ notifierInfo.description }} 站内通知仍会写入。</p>
          <label v-if="draft.notifyProvider === 'webhook'" class="field"
            >Webhook URL<VTextField v-model="draft.webhookUrl" type="url"
          /></label>
          <div class="toolbar">
            <VCheckboxBtn v-model="draft.notifyOn.change" label="变化" />
            <VCheckboxBtn v-model="draft.notifyOn.failure" label="失败" />
            <VCheckboxBtn v-model="draft.notifyOn.block" label="拦截" />
          </div>
        </div>
      </details>
      <div v-if="monitor" class="toolbar steps-footer">
        <VBtn
          v-if="step > 1"
          type="button"
          :disabled="saving || testing || checking"
          @click="go(step - 1)"
        >
          上一步
        </VBtn>
        <span v-if="step === 3 && !draft.enabled" class="hint">当前只保存，启用后才会定时运行</span>
        <span v-else-if="step === 3 && runOnCreate" class="hint"
          >保存后会重新发起一次请求，之后按计划运行</span
        >
        <span v-else-if="step === 3 && !editingId" class="hint"
          >首次采集将在下次定时运行时执行</span
        >
        <VBtn
          v-if="step !== 1 || !template"
          color="primary"
          variant="flat"
          type="submit"
          :disabled="saving || savingName || testing || checking"
        >
          {{
            step === 1
              ? '下一步 · 提取字段'
              : step === 2
                ? '下一步 · 设置计划'
                : saving
                  ? '保存中…'
                  : runOnCreate
                    ? '保存并立即采集'
                    : draft.enabled
                      ? '保存并启用'
                      : '仅保存任务'
          }}
        </VBtn>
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
.workflow-step > .v-btn {
  align-self: flex-start;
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
.steps .v-btn {
  min-width: 0;
  height: 42px;
  padding-inline: 4px;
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
.steps [aria-current] b {
  background: var(--sw-button-gradient);
  color: white;
}
.steps-footer {
  padding-bottom: 12px;
  justify-content: flex-end;
}
@media (min-width: 768px) {
  .steps-footer {
    /* Keep the submit action clear of the shared floating support button. */
    padding-inline-end: 60px;
  }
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
  .steps .v-btn {
    height: 60px;
  }
  .steps :deep(.v-btn__content) {
    flex-direction: column;
    font-size: 12px;
  }
  .rule-grid {
    grid-template-columns: 1fr;
  }
}
</style>
