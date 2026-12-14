<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api } from '@/lib/client'
import { formatDateTime } from '@/lib/format'
import { Copy, FileJson, Link2Off } from '@lucide/vue'
import { type MonitorTemplate, type HistoryEntry } from '@/lib/monitor'
import { useUiStore } from '@/stores/ui'

const props = defineProps<{ collection: 'templates' | 'history' }>()
defineEmits<{ restore: [entry: HistoryEntry]; close: [] }>()
const ui = useUiStore()
const rows = ref<(MonitorTemplate | HistoryEntry)[]>([])
const error = ref('')
const more = ref(false)
const busy = ref(false)
async function load() {
  error.value = ''
  busy.value = true
  try {
    const list = await api<(MonitorTemplate | HistoryEntry)[]>(
      '/debug/saved/' + props.collection + '?offset=' + rows.value.length,
    )
    more.value = list.length === 20
    rows.value.push(...list)
  } catch (e) {
    error.value = String(e)
  } finally {
    busy.value = false
  }
}
async function remove(id: string) {
  const history = props.collection === 'history'
  if (
    !(await ui.confirm({
      title: history ? '删除历史请求' : '取消分享',
      message: history
        ? '删除后将无法从历史恢复这条请求。'
        : '分享链接会立即失效，已创建的任务继续保留。',
      confirmLabel: '确定',
      tone: 'danger',
    }))
  )
    return
  try {
    await api('/debug/saved/' + props.collection + '/' + id, { method: 'DELETE' })
    rows.value = rows.value.filter((row) => row.id !== id)
  } catch (e) {
    error.value = String(e)
  }
}
async function copy(id: string) {
  try {
    await navigator.clipboard.writeText(location.origin + '/pages/new?template=' + id)
    ui.flash('模板链接已复制')
  } catch {
    error.value = '复制失败，请复制模板链接地址'
  }
}
onMounted(load)
</script>
<template>
  <section class="card form-card">
    <div v-if="collection === 'history'" class="toolbar">
      <h2>请求历史</h2>
      <button class="btn-ghost" @click="$emit('close')">收起</button>
    </div>
    <p v-if="collection === 'history'" class="hint">
      只保存试跑配置，不保存响应。导入后可继续编辑，不会自动发送。
    </p>
    <p v-else class="hint">只有你能管理这里的模板，拿到分享链接的人可以使用。</p>
    <div :class="{ 'saved-list': collection === 'history' }">
      <div v-for="row in rows" :key="row.id" class="saved-line">
        <template v-if="'request' in row">
          <div>
            <strong class="mono"
              >{{ row.request.method }} {{ row.request.url.split('?')[0] }}</strong
            >
            <p class="hint">
              {{ formatDateTime(row.saved_at) }} · {{ row.libraries.join(' / ') }}
              {{ row.redacted ? ' · 已过滤敏感字段' : '' }}
            </p>
            <p class="hint params">{{ row.request.url.split('?')[1] }}</p>
          </div>
          <button class="btn-ghost" @click="$emit('restore', row)">一键导入</button>
          <button class="btn-ghost" @click="remove(row.id)">删除</button>
        </template>
        <template v-else>
          <div class="personal">
            <strong><FileJson :size="16" />{{ row.name }}</strong>
            <p class="hint">
              填写{{ row.label }} · {{ row.rules.map((rule) => rule.name).join('、') }}
            </p>
            <code>{{ row.endpoint }}</code>
          </div>
          <RouterLink class="btn-ghost" :to="'/pages/new?template=' + row.id">使用模板</RouterLink>
          <button class="btn-ghost" @click="copy(row.id)"><Copy :size="14" />复制链接</button>
          <button class="btn-ghost" @click="remove(row.id)"><Link2Off :size="14" />取消分享</button>
        </template>
      </div>
    </div>
    <p v-if="!busy && !rows.length && !error" class="guide">
      {{
        collection === 'history'
          ? '还没有试跑记录'
          : '还没有模板。在「新建监控」中配置带查询参数的 HTTPS GET 请求，提取 JSON 字段后，在「设置计划」里选择「保存为模板并分享」。'
      }}
    </p>
    <button v-if="more" class="btn-ghost" :disabled="busy" @click="load">加载更多</button>
    <p v-if="busy" class="hint">正在加载…</p>
    <p v-if="error" role="alert">{{ error }} <button @click="load">重试</button></p>
  </section>
</template>
<style scoped>
.form-card {
  padding: 18px;
}
.guide {
  color: var(--sw-muted);
  background: var(--sw-panel-elevated);
  padding: 18px;
  border-radius: 9px;
  line-height: 1.9;
}
.personal {
  display: grid;
  gap: 6px;
}
.personal strong {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 15px;
}
.personal svg {
  color: var(--sw-accent-text);
  flex: none;
}
.personal code {
  color: var(--sw-faint);
  font-size: 12px;
}

.saved-line {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  padding: 10px 0;
  border-top: 1px solid var(--sw-border);
}
.saved-line > :first-child {
  flex: 1;
  min-width: 150px;
  overflow-wrap: anywhere;
}
.saved-list {
  max-height: 330px;
  overflow: auto;
}
.params {
  white-space: nowrap;
  text-overflow: ellipsis;
  overflow: hidden;
}
</style>
