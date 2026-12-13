<script setup lang="ts">
import { Play } from '@lucide/vue'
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
  if (!editingId.value) {
    replaceDraft(emptyDraft(taskType.value))
    const imported = takeDebugRequest()
    if (imported) {
      const request = imported.request
      draft.url = request.url
      draft.method = request.method
      draft.headers = Object.entries(request.headers).map(([key, value]) => ({ key, value }))
      draft.cookies = Object.entries(request.cookies).map(([key, value]) => ({ key, value }))
      draft.query = Object.entries(request.query).map(([key, value]) => ({ key, value }))
      draft.timeoutSeconds = String(request.timeout_seconds)
      draft.followRedirects = request.follow_redirects
      draft.verifyTls = request.verify_tls
      draft.requester = imported.requester
      draft.bodyMode = request.raw_body !== null ? 'raw' : 'none'
      draft.rawBody = request.raw_body ?? ''
      draft.enabled = false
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
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught.message : '任务读取失败'
  } finally {
    loading.value = false
  }
}

watch(
  () => route.path,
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
    :description="route.meta.description"
    :icon="current.icon"
    :accent="current.accent"
  >
    <template #actions>
      <button v-if="editingId" class="btn-ghost" type="button" :disabled="saving" @click="runNow">
        <Play :size="16" />
        立即运行
      </button>
      <button class="btn-primary" type="button" :disabled="saving || loading" @click="save">
        {{ saving ? '保存中…' : '保存' }}
      </button>
    </template>
    <p v-if="error" class="banner banner-danger" role="alert">{{ error }}</p>
    <form class="stack workflow" @submit.prevent="save">
      <nav class="workflow-nav" aria-label="任务配置步骤">
        <a href="#schedule">调度</a>
        <a href="#request">请求</a>
        <a v-if="taskType !== 'load_test'" href="#target">检测对象</a>
        <a v-if="taskType === 'page_change'" href="#extract">提取与转换</a>
        <a v-if="taskType === 'page_change'" href="#compare">版本对比</a>
        <a v-if="taskType === 'api_check'" href="#assertions">断言</a>
        <a v-if="taskType === 'load_test'" href="#load">压测参数</a>
        <a href="#notify">通知</a>
      </nav>
      <section id="schedule" class="card form-card workflow-step">
        <h2>基本信息</h2>
        <div class="grid-2">
          <label class="field">名称<input v-model="draft.name" maxlength="80" required /></label>
          <label class="field"
            >调度<input
              v-model="draft.schedule"
              placeholder="every 5 minutes 或 */5 * * * *"
              required
          /></label>
        </div>
        <p class="hint">
          支持五段 cron，也支持 every 30s、every 1 minute、每 2 分钟。最短间隔 5 秒。
        </p>
        <label class="field">说明<textarea v-model="draft.description" maxlength="500" /></label>
        <label class="check"
          ><input v-model="draft.enabled" type="checkbox" /><span
            >启用后由调度器按计划触发</span
          ></label
        >
      </section>

      <section id="request" class="card form-card workflow-step">
        <h2>请求</h2>
        <div class="grid-2">
          <label class="field">
            方法
            <select v-model="draft.method">
              <option v-for="method in HTTP_METHODS" :key="method" :value="method">
                {{ method }}
              </option>
            </select>
          </label>
          <label class="field"
            >超时（秒）<input v-model="draft.timeoutSeconds" inputmode="decimal"
          /></label>
        </div>
        <label class="field"
          >地址<input v-model="draft.url" type="url" placeholder="https://example.com" required
        /></label>
        <label class="check"
          ><input v-model="draft.followRedirects" type="checkbox" /><span>跟随重定向</span></label
        >
        <label class="check"
          ><input v-model="draft.verifyTls" type="checkbox" /><span>校验 TLS 证书</span></label
        >
        <details class="details">
          <summary>请求头、查询参数和 Cookie</summary>
          <div class="stack" style="margin-top: 12px">
            <PairEditor
              v-model="draft.headers"
              key-placeholder="Header"
              value-placeholder="值"
              add-label="添加请求头"
            />
            <PairEditor
              v-model="draft.query"
              key-placeholder="参数"
              value-placeholder="值"
              add-label="添加查询参数"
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
          <select v-model="draft.bodyMode">
            <option value="none">无</option>
            <option value="json">JSON</option>
            <option value="form">表单</option>
            <option value="raw">原文</option>
          </select>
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

      <section class="card form-card workflow-step">
        <h2>请求器与代理</h2>
        <div class="grid-2">
          <label class="field">
            请求器
            <select v-model="draft.requester">
              <option v-for="item in requesters" :key="item.name" :value="item.name">
                {{ item.name }}{{ item.implemented ? '' : '（未实现）' }}
              </option>
            </select>
          </label>
          <label class="field">
            代理
            <select v-model="draft.proxyProvider">
              <option v-for="item in proxies" :key="item.name" :value="item.name">
                {{ item.name }}{{ item.implemented ? '' : '（未实现）' }}
              </option>
            </select>
          </label>
        </div>
        <p v-if="requesterInfo" class="hint">{{ requesterInfo.description }}</p>
        <p v-if="proxyInfo" class="hint">{{ proxyInfo.description }}</p>
        <template v-if="draft.proxyProvider === 'static'">
          <label class="field">
            填写方式
            <select v-model="draft.proxyInputMode">
              <option value="fields">协议、服务器和端口</option>
              <option value="url">URL</option>
            </select>
          </label>
          <template v-if="draft.proxyInputMode === 'fields'">
            <div class="grid-2">
              <label class="field">
                协议
                <select v-model="draft.proxyScheme">
                  <option v-for="scheme in PROXY_SCHEMES" :key="scheme" :value="scheme">
                    {{ scheme }}
                  </option>
                </select>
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
      </section>

      <section v-if="taskType !== 'load_test'" id="target" class="card form-card workflow-step">
        <h2>检测对象</h2>
        <label class="field">
          响应内容类型
          <select v-model="draft.targetType">
            <option value="auto">自动 / 混合提取</option>
            <option value="html">HTML 网页</option>
            <option value="json">JSON 接口</option>
            <option value="text">纯文本</option>
          </select>
        </label>
        <p v-if="draft.targetType === 'json'" class="hint">
          检查响应是否为合法 JSON，可用 JSONPath 选择整个响应或指定字段。
        </p>
        <p v-else-if="draft.targetType === 'html'" class="hint">
          可选 CSS、XPath、正则或 HTML 转 Markdown，选择正文区域能减少导航和页脚的干扰。
        </p>
      </section>

      <section v-if="taskType === 'page_change'" id="extract" class="card form-card workflow-step">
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
          <select v-model="rule.kind" aria-label="提取方式" @change="rule.attribute = ''">
            <option
              v-for="kind in EXTRACTOR_KINDS.filter(
                (kind) => extractorAllowed(draft.targetType, kind) || kind === rule.kind,
              )"
              :key="kind"
              :value="kind"
            >
              {{ EXTRACTOR_LABEL[kind] }}
            </option>
          </select>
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
      </section>

      <section v-if="taskType === 'page_change'" id="compare" class="card form-card workflow-step">
        <h2>版本对比</h2>
        <label class="check">
          <input v-model="draft.compareEnabled" type="checkbox" />
          <span>与上一份成功快照自动对比</span>
        </label>
        <p class="hint">
          每次成功提取都保存历史版本，可在运行详情里选择任意两个版本对比。
          新增为绿色，删除为红色，修改为黄色。
        </p>
        <RouterLink v-if="editingId" class="btn-ghost" :to="`/runs?task_id=${editingId}`"
          >查看历史版本</RouterLink
        >
      </section>

      <section v-if="taskType === 'api_check'" id="assertions" class="card form-card workflow-step">
        <h2>断言</h2>
        <p class="hint">
          期望状态码可以让 404 这类响应通过。没有断言时，空的成功响应会记为内容为空。
        </p>
        <div v-for="(item, index) in draft.assertions" :key="index" class="rule-grid">
          <select v-model="item.kind" aria-label="断言类型">
            <option v-for="kind in ASSERTION_KINDS" :key="kind" :value="kind">{{ kind }}</option>
          </select>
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

      <section id="notify" class="card form-card workflow-step">
        <h2>通知</h2>
        <label class="check">
          <input v-model="draft.notifyEnabled" type="checkbox" />
          <span>启用站内与外部通知</span>
        </label>
        <div v-if="draft.notifyEnabled" class="stack">
          <label class="field">
            外部通道
            <select v-model="draft.notifyProvider">
              <option v-for="item in notifiers" :key="item.name" :value="item.name">
                {{ item.name }}{{ item.implemented ? '' : '（未实现）' }}
              </option>
            </select>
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
      </section>
    </form>
  </ModulePageShell>
</template>
