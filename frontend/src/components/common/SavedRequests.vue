<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api } from '@/lib/client'
import { formatDateTime } from '@/lib/format'
import { bilibili, type MonitorTemplate, type HistoryEntry } from '@/lib/monitor'
import { useUiStore } from '@/stores/ui'

const props = defineProps<{ collection: 'templates' | 'history' }>()
defineEmits<{ restore: [entry: HistoryEntry]; close: [] }>()
const ui = useUiStore()
const rows = ref<(MonitorTemplate | HistoryEntry)[]>([])
const error = ref('')
const more = ref(false)
const busy = ref(false)
async function load() {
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
    <div class="toolbar">
      <h2>{{ collection === 'history' ? '请求历史' : '监控模板' }}</h2>
      <button class="btn-ghost" @click="$emit('close')">收起</button>
    </div>
    <p v-if="collection === 'history'" class="hint">
      只保存试跑配置，不保存响应。导入后可继续编辑，不会自动发送。
    </p>
    <div v-else class="saved-line">
      <strong>{{ bilibili.name }} · 每天一次</strong>
      <RouterLink class="btn-primary" to="/pages/new?template=bilibili">输入 UID 使用</RouterLink>
    </div>
    <div class="saved-list">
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
          <strong>{{ row.name }} · {{ row.label }}</strong>
          <RouterLink class="btn-ghost" :to="'/pages/new?template=' + row.id">使用模板</RouterLink>
          <button class="btn-ghost" @click="copy(row.id)">复制链接</button>
          <button class="btn-ghost" @click="remove(row.id)">取消分享</button>
        </template>
      </div>
    </div>
    <p v-if="!busy && !rows.length" class="hint">
      {{
        collection === 'history'
          ? '还没有试跑记录'
          : '在监控的「设置计划」里，可把 GET 请求保存为自己的模板。'
      }}
    </p>
    <button v-if="more" class="btn-ghost" :disabled="busy" @click="load">加载更多</button>
    <p v-if="error" role="alert">{{ error }}</p>
  </section>
</template>
<style scoped>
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
