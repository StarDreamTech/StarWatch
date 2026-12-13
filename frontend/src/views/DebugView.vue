<script setup lang="ts">
import { Code, Copy, Download, FlaskConical, Play, Save } from '@lucide/vue'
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

type Library = 'requests' | 'httpx' | 'curl_cffi'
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
const importedForm = ref<{ text: string; pairs: string } | null>(null)
const timeout = ref(15)
const follow = ref(true)
const verify = ref(true)
const selected = ref<Library[]>([...libraries])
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
watch(url, (value) => {
  try {
    query.value = [...new URL(value).searchParams].map(([key, value]) => ({ key, value }))
  } catch {
    query.value = []
  }
})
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
  const address = new URL(url.value)
  if (!['http:', 'https:'].includes(address.protocol)) throw new Error('只支持 HTTP(S) URL')
  const currentQuery = query.value
    .filter((row) => row.key || row.value)
    .map((row) => [row.key, row.value])
  if (JSON.stringify([...address.searchParams]) !== JSON.stringify(currentQuery)) {
    address.search = ''
    for (const [key, value] of currentQuery) address.searchParams.append(key, value)
  }
  const requestHeaders = record(headers.value, '请求头')
  let raw: string | null = null
  if (bodyMode.value === 'json') {
    JSON.parse(body.value)
    raw = body.value
    if (!Object.keys(requestHeaders).some((key) => key.toLowerCase() === 'content-type'))
      requestHeaders['Content-Type'] = 'application/json'
  } else if (bodyMode.value === 'form') {
    raw =
      importedForm.value?.pairs === JSON.stringify(form.value)
        ? importedForm.value.text
        : new URLSearchParams(
            form.value.filter((row) => row.key || row.value).map((row) => [row.key, row.value]),
          ).toString()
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
    timeout_seconds: timeout.value,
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
    url.value = spec.url
    method.value = spec.method
    headers.value = pairs(spec.headers)
    cookies.value = pairs(spec.cookies)
    timeout.value = Math.min(spec.timeout_seconds, 30)
    follow.value = spec.follow_redirects
    verify.value = spec.verify_tls
    const contentType =
      Object.entries(spec.headers).find(([key]) => key.toLowerCase() === 'content-type')?.[1] ?? ''
    body.value = spec.raw_body ?? ''
    bodyMode.value =
      spec.raw_body === null
        ? 'none'
        : contentType.includes('application/json')
          ? 'json'
          : contentType.includes('application/x-www-form-urlencoded')
            ? 'form'
            : 'raw'
    form.value =
      bodyMode.value === 'form'
        ? [...new URLSearchParams(body.value)].map(([key, value]) => ({ key, value }))
        : []
    importedForm.value =
      bodyMode.value === 'form' ? { text: body.value, pairs: JSON.stringify(form.value) } : null
    editorTab.value = spec.raw_body === null ? 'headers' : 'body'
    results.value = []
  } catch (caught) {
    error.value = message(caught)
  } finally {
    importing.value = false
  }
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
    results.value = await api<Result[]>('/debug/run', {
      method: 'POST',
      body: JSON.stringify({ request: spec, libraries: selected.value, extract_links: true }),
    })
    runRevision.value = startedRevision
    activeLibrary.value = results.value[0]?.response.requester as Library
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
    handoffDebugRequest(specification(), activeLibrary.value)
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
    <template #actions
      ><button class="btn-ghost" :disabled="!url || running" @click="saveMonitor">
        <Save :size="14" />转为监控
      </button></template
    >
    <div v-if="error" class="banner banner-danger" role="alert">{{ error }}</div>
    <section class="card debug-import">
      <label class="field"
        ><span>URL / cURL</span
        ><textarea
          v-model="source"
          aria-label="URL 或 cURL"
          rows="2"
          spellcheck="false"
          placeholder="粘贴网址，或浏览器开发者工具中复制的 cURL（bash / POSIX）"
        />
      </label>
      <button class="btn-ghost" :disabled="!source.trim() || importing" @click="importRequest">
        {{ importing ? '导入中…' : '导入请求' }}
      </button>
    </section>
    <div class="debug-workspace">
      <section class="card debug-request">
        <div class="debug-section-title">
          <strong>请求配置</strong><span class="hint">每库独立会话 · 单次执行</span>
        </div>
        <div class="debug-address">
          <select v-model="method" class="control" aria-label="请求方法">
            <option v-for="item in HTTP_METHODS" :key="item">{{ item }}</option></select
          ><input
            v-model="url"
            class="control mono"
            aria-label="请求 URL"
            placeholder="https://example.com"
          />
        </div>
        <nav class="debug-tabs" aria-label="请求编辑">
          <button
            v-for="tab in [
              { id: 'headers', label: 'Headers', count: headers.length },
              { id: 'query', label: '查询参数', count: query.length },
              { id: 'body', label: 'Body', count: bodyMode === 'none' ? 0 : 1 },
              { id: 'cookies', label: 'Cookies', count: cookies.length },
            ]"
            :key="tab.id"
            :aria-pressed="editorTab === tab.id"
            @click="editorTab = tab.id"
          >
            {{ tab.label }}<small>{{ tab.count }}</small>
          </button>
        </nav>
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
            <select v-model="bodyMode" class="control" aria-label="数据体类型">
              <option value="none">无正文</option>
              <option value="json">JSON</option>
              <option value="form">表单（URL encoded）</option>
              <option value="raw">原文</option>
            </select>
            <PairEditor
              v-if="bodyMode === 'form'"
              v-model="form"
              key-placeholder="表单名称"
              value-placeholder="表单值"
              add-label="添加表单字段"
            />
            <textarea
              v-else-if="bodyMode !== 'none'"
              v-model="body"
              class="control mono debug-body"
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
            <input
              v-model.number="timeout"
              type="number"
              min="0.1"
              max="30"
              step="0.1"
              aria-label="超时秒数"
            />
            秒</label
          ><label class="check"><input v-model="follow" type="checkbox" />跟随重定向</label
          ><label class="check"><input v-model="verify" type="checkbox" />校验 TLS</label>
        </div>
        <div class="debug-run">
          <div class="debug-libraries">
            <label v-for="library in libraries" :key="library" class="check"
              ><input v-model="selected" type="checkbox" :value="library" />{{ library }}</label
            >
          </div>
          <button class="btn-primary" :disabled="running || !url || !selected.length" @click="run">
            <Play :size="14" />{{ running ? '请求中…' : '分别试跑' }}
          </button>
        </div>
        <p class="hint">
          curl_cffi 使用 Chrome TLS 指纹；HTTP
          响应成功后仍需核对目标内容。请求和凭证仅在当前页面内存中保留。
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
                  <button
                    class="debug-library-button"
                    :aria-pressed="activeLibrary === row.response.requester"
                    @click="activeLibrary = row.response.requester as Library"
                  >
                    {{ row.response.requester }}
                  </button>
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
        <nav class="debug-tabs" aria-label="响应查看">
          <button
            v-for="tab in [
              { id: 'body', label: '正文' },
              { id: 'headers', label: '响应头' },
              { id: 'links', label: `链接 ${result?.links.length ?? 0}` },
              { id: 'code', label: 'Python 代码' },
            ]"
            :key="tab.id"
            :aria-pressed="outputTab === tab.id"
            @click="outputTab = tab.id"
          >
            {{ tab.label }}
          </button>
        </nav>
        <div class="debug-output">
          <template v-if="outputTab === 'code'">
            <div class="toolbar">
              <select v-model="codeLibrary" class="control" aria-label="代码请求库">
                <option v-for="library in libraries" :key="library">{{ library }}</option></select
              ><button class="btn-ghost" @click="exportCode"><Code :size="14" />生成代码</button
              ><button v-if="code" class="icon-btn" aria-label="复制代码" @click="copy(code)">
                <Copy :size="14" /></button
              ><button
                v-if="code"
                class="icon-btn"
                aria-label="下载代码"
                @click="download(code, `${codeLibrary}_request.py`)"
              >
                <Download :size="14" />
              </button>
            </div>
            <pre v-if="code" class="pre mono">{{ code }}</pre>
            <p v-else class="debug-placeholder">按当前编辑配置生成可运行的 Python 代码。</p>
          </template>
          <template v-else-if="result">
            <p class="debug-final-url mono">{{ result.response.final_url }}</p>
            <p v-if="result.response.error_message" class="banner banner-danger">
              {{ result.response.error_message }}
            </p>
            <template v-if="outputTab === 'body'"
              ><p v-if="result.response.body_truncated" class="hint">
                正文已截断，仅显示前 200000 字符。
              </p>
              <pre class="pre mono">{{ result.response.body || '（无正文）' }}</pre>
            </template>
            <pre v-else-if="outputTab === 'headers'" class="pre mono">{{
              JSON.stringify(result.response.headers, null, 2)
            }}</pre>
            <template v-else
              ><div class="toolbar">
                <span class="hint">绝对地址 · HTTP(S) · 去重</span
                ><button
                  class="btn-ghost"
                  :disabled="!result.links.length"
                  @click="download(result.links.join('\n'), 'links.txt')"
                >
                  <Download :size="14" />导出链接
                </button>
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
