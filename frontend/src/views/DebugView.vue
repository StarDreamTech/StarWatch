<script setup lang="ts">
import { VTextarea } from 'vuetify/components/VTextarea'
import { VTextField } from 'vuetify/components/VTextField'
import { VTab, VTabs } from 'vuetify/components/VTabs'
import { VBtn } from 'vuetify/components/VBtn'
import { VCheckboxBtn } from 'vuetify/components/VCheckbox'
import AppSelect from '@/components/common/AppSelect.vue'
import {
  BrushCleaning,
  History,
  LayoutTemplate,
  Code,
  Copy,
  Download,
  FlaskConical,
  Play,
  Save,
} from '@lucide/vue'
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import ModulePageShell from '@/components/common/ModulePageShell.vue'
import OutcomeBadge from '@/components/common/OutcomeBadge.vue'
import PairEditor from '@/components/common/PairEditor.vue'
import { api } from '@/lib/client'
import { HTTP_METHODS } from '@/lib/constants'
import { handoffDebugRequest } from '@/lib/debugTransfer'
import type { Pair } from '@/lib/taskDraft'
import { useUiStore } from '@/stores/ui'
import type { FetchEnvelope, HttpMethod, RequestSpec } from '@/types/api'

import {
  splitAddress,
  encodedForm,
  requestBodyFields,
  withParams,
  formattedBody,
  type HistoryEntry,
  type Library,
} from '@/lib/monitor'
import SavedRequests from '@/components/common/SavedRequests.vue'
interface Result {
  response: FetchEnvelope
  links: string[]
  links_truncated: boolean
}
const libraries: Library[] = ['requests', 'httpx', 'curl_cffi']
const ui = useUiStore()
const router = useRouter()
const source = ref('')
const url = ref('')
const method = ref<HttpMethod>('GET')
const headers = ref<Pair[]>([])
const cookies = ref<Pair[]>([])
const query = ref<Pair[]>([])
const bodyMode = ref('none')
const body = ref('')
const form = ref<Pair[]>([])
const importedForm = ref<string>()
const timeout = ref('15')
const follow = ref(true)
const verify = ref(true)
const selected = ref<Library[]>(['requests'])
const showHistory = ref(false)
const original = ref('')
const editorTab = ref('headers')
const outputTab = ref('body')
const results = ref<Result[]>([])
const activeLibrary = ref<Library>('requests')
const codeLibrary = ref<Library>('requests')
const code = ref('')
watch(codeLibrary, () => {
  code.value = ''
})
const error = ref('')
const running = ref(false)
const importing = ref(false)
const revision = ref(0)
const runRevision = ref(-1)
const result = computed(() =>
  results.value.find((row) => row.response.requester === activeLibrary.value),
)
const changed = computed(() => results.value.length > 0 && runRevision.value !== revision.value)
const pairs = (value: Record<string, string>) =>
  Object.entries(value).map(([key, value]) => ({ key, value }))
const removable = (row: Pair) =>
  ['cookie', 'referer', 'referrer'].includes(row.key.trim().toLowerCase())
const removableCount = computed(
  () =>
    headers.value.filter(removable).length +
    cookies.value.filter((row) => row.key || row.value).length,
)
function clearBrowserHeaders() {
  ui.flash('已移除 ' + removableCount.value + ' 项浏览器请求信息')
  headers.value = headers.value.filter((row) => !removable(row))
  cookies.value = []
}
function splitPastedUrl() {
  if (!url.value.includes('?')) return
  try {
    const parsed = splitAddress(url.value)
    url.value = parsed.url
    original.value = parsed.original
    query.value = parsed.query
    editorTab.value = 'query'
  } catch {
    return
  }
}
watch(
  [url, method, headers, cookies, query, bodyMode, body, form, timeout, follow, verify],
  () => {
    revision.value++
    code.value = ''
  },
  { deep: true },
)

function record(rows: Pair[], title: string) {
  const output: Record<string, string> = {}
  const seen = new Set<string>()
  for (const row of rows) {
    if (!row.key.trim() && !row.value) continue
    const key = row.key.trim()
    if (!key) throw new Error(`${title}名称不能为空`)
    const normalized = title === '请求头' ? key.toLowerCase() : key
    if (seen.has(normalized)) throw new Error(`${title}有重复名称：${key}，请合并后发送`)
    seen.add(normalized)
    output[key] = row.value
  }
  return output
}

function specification(): RequestSpec {
  const seconds = Number(timeout.value)
  if (!Number.isFinite(seconds) || seconds < 0.1 || seconds > 30)
    throw new Error('超时时间应在 0.1 到 30 秒之间')
  const address = new URL(withParams(url.value, query.value, original.value))
  if (!['http:', 'https:'].includes(address.protocol)) throw new Error('只支持 HTTP(S) URL')
  const requestHeaders = record(headers.value, '请求头')
  let raw: string | null = null
  if (bodyMode.value === 'json') {
    JSON.parse(body.value)
    raw = body.value
    if (!Object.keys(requestHeaders).some((key) => key.toLowerCase() === 'content-type'))
      requestHeaders['Content-Type'] = 'application/json'
  } else if (bodyMode.value === 'form') {
    raw = encodedForm(form.value, importedForm.value)
    if (!Object.keys(requestHeaders).some((key) => key.toLowerCase() === 'content-type'))
      requestHeaders['Content-Type'] = 'application/x-www-form-urlencoded'
  } else if (bodyMode.value === 'raw') raw = body.value
  return {
    url: address.toString(),
    method: method.value,
    headers: requestHeaders,
    query: {},
    cookies: record(cookies.value, 'Cookie'),
    raw_body: raw,
    json_body: null,
    form_body: null,
    timeout_seconds: seconds,
    follow_redirects: follow.value,
    verify_tls: verify.value,
  }
}

async function importRequest() {
  error.value = ''
  importing.value = true
  try {
    const spec = await api<RequestSpec>('/debug/import', {
      method: 'POST',
      body: JSON.stringify({ text: source.value }),
    })
    applyRequest(spec)
    source.value = ''
  } catch (caught) {
    error.value = message(caught)
  } finally {
    importing.value = false
  }
}

function applyRequest(spec: RequestSpec) {
  const parsed = splitAddress(spec.url, spec.query)
  url.value = parsed.url
  query.value = parsed.query
  original.value = parsed.original
  method.value = spec.method
  headers.value = pairs(spec.headers)
  cookies.value = pairs(spec.cookies)
  timeout.value = String(Math.min(spec.timeout_seconds, 30))
  follow.value = spec.follow_redirects
  verify.value = spec.verify_tls
  const data = requestBodyFields(spec)
  bodyMode.value = data.bodyMode
  body.value = data.bodyMode === 'json' ? data.jsonText : data.rawBody
  form.value = data.formPairs
  importedForm.value = data.importedBodyMode === 'form' ? data.rawBody : undefined
  editorTab.value = bodyMode.value !== 'none' ? 'body' : query.value.length ? 'query' : 'headers'
  results.value = []
  code.value = ''
  error.value = ''
}
function restore(entry: HistoryEntry) {
  applyRequest(entry.request)
  source.value = ''
  showHistory.value = false
  selected.value = [...entry.libraries]
  activeLibrary.value = selected.value[0]
  codeLibrary.value = selected.value[0]
  ui.flash(entry.redacted ? '已恢复，敏感字段需重新填写' : '已导入历史请求')
}
function message(caught: unknown) {
  return caught instanceof Error ? caught.message : '操作失败'
}
async function run() {
  error.value = ''
  try {
    const spec = specification()
    if (!selected.value.length) throw new Error('至少选择一个请求库')
    running.value = true
    const startedRevision = revision.value
    showHistory.value = false
    results.value = await api<Result[]>('/debug/run', {
      method: 'POST',
      body: JSON.stringify({ request: spec, libraries: selected.value, extract_links: true }),
    })
    runRevision.value = startedRevision
    activeLibrary.value = (
      results.value.find((r) => r.response.outcome === 'success') ?? results.value[0]
    ).response.requester as Library
    outputTab.value = 'body'
  } catch (caught) {
    error.value = message(caught)
  } finally {
    running.value = false
  }
}
async function exportCode() {
  error.value = ''
  try {
    const revisionBefore = revision.value
    const libraryBefore = codeLibrary.value
    const response = await api<{ code: string }>('/debug/code', {
      method: 'POST',
      body: JSON.stringify({ request: specification(), library: codeLibrary.value }),
    })
    if (revisionBefore !== revision.value || libraryBefore !== codeLibrary.value) return
    code.value = response.code
    outputTab.value = 'code'
  } catch (caught) {
    error.value = message(caught)
  }
}
async function copy(text: string) {
  try {
    await navigator.clipboard.writeText(text)
    ui.flash('已复制')
  } catch {
    error.value = '复制失败，请下载文件或手动选择文本'
  }
}
function download(text: string, name: string) {
  const address = URL.createObjectURL(new Blob([text], { type: 'text/plain;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = address
  link.download = name
  link.click()
  URL.revokeObjectURL(address)
}
async function saveMonitor() {
  try {
    handoffDebugRequest(
      specification(),
      result.value ? activeLibrary.value : (selected.value[0] ?? 'requests'),
      changed.value ? undefined : result.value?.response,
    )
    await router.push('/pages/new')
  } catch (caught) {
    error.value = message(caught)
  }
}
</script>

<template>
  <ModulePageShell
    title="请求调试台"
    description="导入请求、修改参数，用不同库分别试跑，再导出采集代码。"
    :icon="FlaskConical"
    accent="cyan"
  >
    <template #actions>
      <VBtn :disabled="running" @click="showHistory = !showHistory">
        <History :size="15" />请求历史
      </VBtn>
      <VBtn to="/pages/templates"><LayoutTemplate :size="15" />监控模板</VBtn>
      <VBtn
        :variant="result ? 'flat' : 'outlined'"
        color="primary"
        :disabled="!url || running"
        @click="saveMonitor"
      >
        <Save :size="14" />转为监控
      </VBtn></template
    >
    <div v-if="error" class="banner banner-danger" role="alert">{{ error }}</div>
    <SavedRequests
      v-if="showHistory"
      collection="history"
      @restore="restore"
      @close="showHistory = false"
    />
    <section class="card debug-import">
      <label class="field"
        ><span>URL / cURL</span
        ><VTextarea
          v-model="source"
          aria-label="URL 或 cURL"
          :rows="2"
          auto-grow
          :max-rows="6"
          spellcheck="false"
          placeholder="粘贴网址，或浏览器开发者工具中复制的 cURL（bash / POSIX）"
        />
      </label>
      <VBtn
        class="self-end"
        color="primary"
        variant="tonal"
        :disabled="!source.trim() || importing"
        @click="importRequest"
      >
        {{ importing ? '导入中…' : '导入请求' }}
      </VBtn>
    </section>
    <div class="debug-workspace">
      <section class="card debug-request">
        <div class="debug-section-title">
          <strong>请求配置</strong>
          <VBtn
            v-if="removableCount"
            variant="tonal"
            size="small"
            color="primary"
            type="button"
            @click="clearBrowserHeaders"
          >
            <BrushCleaning :size="15" />移除 Cookie 和 Referer
            <span class="rounded-md bg-panel px-1.5 tabular-nums">{{ removableCount }}</span>
          </VBtn>
          <span v-else class="hint">试跑后自动去重保存 · 过滤常见凭据</span>
        </div>
        <div class="debug-address">
          <AppSelect v-model="method" aria-label="请求方法" :options="HTTP_METHODS" /><VTextField
            v-model="url"
            class="mono"
            aria-label="请求 URL"
            placeholder="https://example.com"
            @change="splitPastedUrl"
          />
        </div>
        <VTabs
          v-model="editorTab"
          color="primary"
          density="compact"
          class="debug-tabs"
          aria-label="请求编辑"
        >
          <VTab
            v-for="tab in [
              { id: 'headers', label: 'Headers', count: headers.length },
              { id: 'query', label: '查询参数', count: query.length },
              { id: 'body', label: 'Body', count: bodyMode === 'none' ? 0 : 1 },
              { id: 'cookies', label: 'Cookies', count: cookies.length },
            ]"
            :key="tab.id"
            :value="tab.id"
          >
            {{ tab.label }}<small>{{ tab.count }}</small>
          </VTab>
        </VTabs>
        <div class="debug-editor">
          <PairEditor
            v-if="editorTab === 'headers'"
            v-model="headers"
            key-placeholder="Header 名称"
            value-placeholder="Header 值"
            add-label="添加请求头"
          />
          <PairEditor
            v-if="editorTab === 'query'"
            v-model="query"
            key-placeholder="参数名称"
            value-placeholder="参数值"
            add-label="添加查询参数"
          />
          <PairEditor
            v-if="editorTab === 'cookies'"
            v-model="cookies"
            key-placeholder="Cookie 名称"
            value-placeholder="Cookie 值"
            add-label="添加 Cookie"
          />
          <div v-if="editorTab === 'body'" class="stack">
            <AppSelect
              v-model="bodyMode"
              aria-label="数据体类型"
              :options="[
                { value: 'none', label: '无正文' },
                { value: 'json', label: 'JSON' },
                { value: 'form', label: '表单（URL encoded）' },
                { value: 'raw', label: '原文' },
              ]"
            />
            <PairEditor
              v-if="bodyMode === 'form'"
              v-model="form"
              key-placeholder="表单名称"
              value-placeholder="表单值"
              add-label="添加表单字段"
            />
            <VTextarea
              v-else-if="bodyMode !== 'none'"
              v-model="body"
              class="mono"
              :rows="7"
              aria-label="数据体"
              spellcheck="false"
              placeholder="输入请求正文"
            />
            <p v-else class="debug-placeholder">这个请求不发送数据体。</p>
          </div>
        </div>
        <div class="debug-options">
          <label class="check"
            >超时
            <VTextField
              v-model="timeout"
              class="timeout-input"
              type="number"
              min="0.1"
              max="30"
              step="0.1"
              aria-label="超时秒数"
            />
            秒</label
          ><VCheckboxBtn v-model="follow" label="跟随重定向" /><VCheckboxBtn
            v-model="verify"
            label="校验 TLS"
          />
        </div>
        <div class="debug-run">
          <div class="debug-libraries">
            <VCheckboxBtn
              v-for="library in libraries"
              :key="library"
              v-model="selected"
              :value="library"
              :label="library"
            />
          </div>
          <VBtn
            color="primary"
            variant="flat"
            :disabled="running || !url || !selected.length"
            @click="run"
          >
            <Play :size="14" />{{ running ? '请求中…' : '分别试跑' }}
          </VBtn>
        </div>
        <p class="hint">
          curl_cffi 使用 Chrome TLS 指纹；HTTP 响应成功后仍需核对目标内容。试跑配置存入历史，Cookie
          和常见认证字段会被移除。请先检查正文中是否含有隐私信息。
        </p>
      </section>
      <section class="card debug-response">
        <div class="debug-section-title">
          <strong>响应对比</strong
          ><span class="hint">{{
            results.length ? `${results.length} 个库已返回` : '等待试跑'
          }}</span>
        </div>
        <p v-if="changed" class="banner" role="status">
          请求已修改，以下是上一次结果，请重新试跑。
        </p>
        <div v-if="results.length" class="table-wrap">
          <table class="data-table debug-results">
            <thead>
              <tr>
                <th>请求库</th>
                <th>HTTP</th>
                <th>耗时</th>
                <th>结果</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in results"
                :key="row.response.requester"
                :class="{ selected: activeLibrary === row.response.requester }"
              >
                <td>
                  <VBtn
                    variant="text"
                    size="small"
                    class="min-w-0 px-1 font-mono"
                    :color="activeLibrary === row.response.requester ? 'primary' : undefined"
                    :aria-pressed="activeLibrary === row.response.requester"
                    @click="activeLibrary = row.response.requester as Library"
                  >
                    {{ row.response.requester }}
                  </VBtn>
                </td>
                <td>{{ row.response.status_code ?? '—' }}</td>
                <td>
                  {{ row.response.latency_ms === null ? '—' : `${row.response.latency_ms} ms` }}
                </td>
                <td><OutcomeBadge :outcome="row.response.outcome" /></td>
              </tr>
            </tbody>
          </table>
        </div>
        <VTabs
          v-model="outputTab"
          color="primary"
          density="compact"
          class="debug-tabs"
          aria-label="响应查看"
        >
          <VTab
            v-for="tab in [
              { id: 'body', label: '正文' },
              { id: 'headers', label: '响应头' },
              { id: 'links', label: `链接 ${result?.links.length ?? 0}` },
              { id: 'code', label: 'Python 代码' },
            ]"
            :key="tab.id"
            :value="tab.id"
          >
            {{ tab.label }}
          </VTab>
        </VTabs>
        <div class="debug-output">
          <template v-if="outputTab === 'code'">
            <div class="toolbar">
              <AppSelect v-model="codeLibrary" aria-label="代码请求库" :options="libraries" /><VBtn
                @click="exportCode"
                ><Code :size="14" />生成代码</VBtn
              ><VBtn
                v-if="code"
                icon
                variant="text"
                size="small"
                aria-label="复制代码"
                @click="copy(code)"
              >
                <Copy :size="14" /></VBtn
              ><VBtn
                v-if="code"
                icon
                variant="text"
                size="small"
                aria-label="下载代码"
                @click="download(code, `${codeLibrary}_request.py`)"
              >
                <Download :size="14" />
              </VBtn>
            </div>
            <pre v-if="code" class="pre mono">{{ code }}</pre>
            <p v-else class="debug-placeholder">按当前编辑配置生成可运行的 Python 代码。</p>
          </template>
          <template v-else-if="result">
            <details v-if="result.response.final_url" class="debug-final-url mono">
              <summary>{{ result.response.final_url.split('?')[0] }} · 完整地址</summary>
              {{ result.response.final_url }}
            </details>
            <p v-if="result.response.error_message" class="banner banner-danger">
              {{ result.response.error_message }}
            </p>
            <template v-if="outputTab === 'body'"
              ><p v-if="result.response.body_truncated" class="hint">
                正文已截断，仅显示前 200000 字符。
              </p>
              <pre class="pre mono">{{ formattedBody(result.response.body) || '（无正文）' }}</pre>
            </template>
            <pre v-else-if="outputTab === 'headers'" class="pre mono">{{
              JSON.stringify(result.response.headers, null, 2)
            }}</pre>
            <template v-else
              ><div class="toolbar">
                <span class="hint">绝对地址 · HTTP(S) · 去重</span
                ><VBtn
                  :disabled="!result.links.length"
                  @click="download(result.links.join('\n'), 'links.txt')"
                >
                  <Download :size="14" />导出链接
                </VBtn>
              </div>
              <p v-if="result.links_truncated || result.response.body_truncated" class="hint">
                结果已截断，链接列表可能不完整（最多 1000 条）。
              </p>
              <pre class="pre mono">{{
                result.links.join('\n') || '没有提取到链接；请检查响应是否为目标 HTML。'
              }}</pre>
            </template>
          </template>
          <div v-else class="debug-placeholder">
            <FlaskConical :size="30" />
            <p>输入请求，查看不同库的实际响应。</p>
            <span class="hint">状态码、耗时、正文、响应头和页面链接</span>
          </div>
        </div>
      </section>
    </div>
  </ModulePageShell>
</template>

<style scoped>
.debug-section-title {
  min-height: 53px;
  padding: 10px 16px;
  flex-wrap: wrap;
}
.debug-section-title strong {
  font-size: 15px;
}
.debug-address :deep(.sw-select) {
  font-weight: 700;
  color: var(--sw-accent-text);
}
</style>
