<script setup lang="ts">
import DataTablePager from './data-table/DataTablePager.vue'
import { VBtn } from 'vuetify/components/VBtn'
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
const page = ref(1)
const size = ref(20)
let request = 0
async function load(next = page.value, limit = size.value): Promise<void> {
  const version = ++request
  error.value = ''
  busy.value = true
  try {
    const list = await api<(MonitorTemplate | HistoryEntry)[]>(
      '/debug/saved/' +
        props.collection +
        '?limit=' +
        (limit + 1) +
        '&offset=' +
        (next - 1) * limit,
    )
    if (version !== request) return
    if (!list.length && next > 1) return load(next - 1, limit)
    page.value = next
    size.value = limit
    more.value = list.length > limit
    rows.value = list.slice(0, limit)
  } catch (e) {
    error.value = String(e)
  } finally {
    if (version === request) busy.value = false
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
    await load()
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
onMounted(() => void load())
</script>
<template>
  <section class="card form-card">
    <div v-if="collection === 'history'" class="toolbar">
      <h2>请求历史</h2>
      <VBtn @click="$emit('close')">收起</VBtn>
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
          <VBtn @click="$emit('restore', row)">一键导入</VBtn>
          <VBtn @click="remove(row.id)">删除</VBtn>
        </template>
        <template v-else>
          <div class="personal">
            <strong><FileJson :size="16" />{{ row.name }}</strong>
            <p class="hint">
              填写{{ row.label }} · {{ row.rules.map((rule) => rule.name).join('、') }}
            </p>
            <code>{{ row.endpoint }}</code>
          </div>
          <VBtn :to="'/pages/new?template=' + row.id">使用模板</VBtn>
          <VBtn @click="copy(row.id)"><Copy :size="14" />复制链接</VBtn>
          <VBtn @click="remove(row.id)"><Link2Off :size="14" />取消分享</VBtn>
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
    <DataTablePager
      :page="page"
      :page-size="size"
      :sizes="[10, 20, 40]"
      :has-next="more"
      :loading="busy"
      @change="load"
    />
    <p v-if="busy" class="hint">正在加载…</p>
    <p v-if="error" role="alert">{{ error }} <VBtn size="small" @click="load()">重试</VBtn></p>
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
