<script setup lang="ts">
import AppSelect from '@/components/common/AppSelect.vue'
import { ScrollText } from '@lucide/vue'
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import DataTable, { type TableColumn, type TableRow } from '@/components/common/DataTable.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import LoadingSkeleton from '@/components/common/LoadingSkeleton.vue'
import ModulePageShell from '@/components/common/ModulePageShell.vue'
import OutcomeBadge from '@/components/common/OutcomeBadge.vue'
import { ApiError, api, withQuery } from '@/lib/client'
import { LIST_POLL_MS, OUTCOME_LABEL, PAGE_SIZE, TASK_TYPE_LABEL } from '@/lib/constants'
import { formatDateTime, formatLatency } from '@/lib/format'
import { moduleById } from '@/lib/navigation'
import { useUiStore } from '@/stores/ui'
import { useCatalogStore } from '@/stores/catalog'
import type { Outcome, Page, RunSummary } from '@/types/api'

const runs = ref<RunSummary[]>([])
const ui = useUiStore()
const catalog = useCatalogStore()
const keyword = ref('')
const dateFrom = ref('')
const dateTo = ref('')
const selected = ref<string[]>([])
const deleting = ref(false)
let version = 0
let debounce = 0

function boundary(value: string, nextDay = false) {
  if (!value) return undefined
  const date = new Date(value + 'T00:00:00')
  if (nextDay) date.setDate(date.getDate() + 1)
  return date.toISOString()
}

const total = ref(0)
const page = ref(1)
const outcome = ref<Outcome | ''>('')
const loading = ref(true)
const error = ref('')
const current = moduleById('runs')
const route = useRoute()
const taskId = computed(() => (typeof route.query.task_id === 'string' ? route.query.task_id : ''))
let timer = 0

const columns: TableColumn[] = [
  { key: 'select', label: '选择' },
  { key: 'time', label: '开始时间', sortable: true },
  { key: 'name', label: '任务', sortable: true },
  { key: 'type', label: '类型' },
  { key: 'outcome', label: '结果' },
  { key: 'status', label: '状态码' },
  { key: 'latency', label: '耗时' },
  { key: 'expires', label: '保留期限' },
  { key: 'summary', label: '摘要' },
]

const rows = computed<TableRow[]>(() =>
  runs.value.map((run) => ({
    id: run.id,
    cells: {
      select: '',
      expires: run.expires_at
        ? new Date(run.expires_at).toLocaleDateString('zh-CN') + ' 到期'
        : '永久',
      time: formatDateTime(run.started_at),
      name: run.task_name,
      type: TASK_TYPE_LABEL[run.task_type],
      outcome: '',
      status: run.status_code === null ? '—' : String(run.status_code),
      latency: formatLatency(run.latency_ms),
      summary: run.summary,
    },
  })),
)

async function load() {
  const currentVersion = ++version
  error.value = ''
  if (dateFrom.value && dateTo.value && dateTo.value < dateFrom.value) {
    error.value = '结束日期不能早于开始日期'
    loading.value = false
    runs.value = []
    total.value = 0
    return
  }
  try {
    const result = await api<Page<RunSummary>>(
      withQuery('/runs', {
        task_id: taskId.value || undefined,
        q: keyword.value.trim() || undefined,
        since: boundary(dateFrom.value),
        until: boundary(dateTo.value, true),
        outcome: outcome.value || undefined,
        limit: PAGE_SIZE,
        offset: (page.value - 1) * PAGE_SIZE,
      }),
    )
    if (currentVersion !== version || selected.value.length) return
    if (!result.items.length && page.value > 1) {
      page.value = Math.max(1, Math.ceil(result.total / PAGE_SIZE))
      await load()
      return
    }
    runs.value = result.items
    total.value = result.total
  } catch (caught) {
    if (currentVersion !== version) return
    error.value = caught instanceof ApiError ? caught.message : '运行记录加载失败'
  } finally {
    if (currentVersion === version) loading.value = false
  }
}

function goToPage(next: number) {
  selected.value = []
  page.value = next
  loading.value = true
  void load()
}

watch([outcome, taskId, keyword, dateFrom, dateTo], () => {
  version++
  selected.value = []
  loading.value = true
  window.clearTimeout(debounce)
  debounce = window.setTimeout(() => goToPage(1), 250)
})

onMounted(() => {
  void load()
  timer = window.setInterval(() => {
    if (!selected.value.length && !loading.value && !deleting.value) void load()
  }, LIST_POLL_MS)
})
onUnmounted(() => {
  window.clearTimeout(debounce)
  window.clearInterval(timer)
})

function reset() {
  keyword.value = dateFrom.value = dateTo.value = outcome.value = ''
}

async function deleteSelected() {
  if (!selected.value.length || deleting.value) return
  const ids = [...selected.value]
  const names = [
    ...new Set(runs.value.filter((row) => ids.includes(row.id)).map((row) => row.task_name)),
  ]
  const accepted = await ui.confirm({
    title: '永久删除 ' + ids.length + ' 条日志？',
    message:
      '将删除「' +
      names.slice(0, 2).join('」「') +
      '」' +
      (names.length > 2 ? '等任务' : '') +
      '的所选运行记录、响应正文和历史提取结果。此操作无法撤销。数值曲线、最新对比快照和通知仍会保留。',
    confirmLabel: '确认删除日志',
    tone: 'danger',
  })
  if (!accepted) return
  deleting.value = true
  try {
    const result = await api<{ deleted: number }>('/runs/delete', {
      method: 'POST',
      body: JSON.stringify({ ids, confirmed: true }),
    })
    ui.flash('已删除 ' + result.deleted + ' 条运行日志')
    selected.value = []
    await Promise.all([load(), catalog.refresh()])
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught.message : '删除失败'
  } finally {
    deleting.value = false
  }
}

function runById(id: string): RunSummary | undefined {
  return runs.value.find((item) => item.id === id)
}
</script>

<template>
  <ModulePageShell
    :title="current.name"
    :description="$route.meta.description"
    :icon="current.icon"
    :accent="current.accent"
  >
    <div class="filters">
      <label class="field"
        >任务名称<input v-model="keyword" maxlength="100" type="search" placeholder="搜索任务名称"
      /></label>
      <label class="field">
        结果
        <AppSelect
          v-model="outcome"
          :options="[
            { value: '', label: '全部' },
            ...Object.entries(OUTCOME_LABEL).map(([value, label]) => ({ value, label })),
          ]"
        />
      </label>
      <label class="field"
        >开始日期<input v-model="dateFrom" type="date" :max="dateTo || undefined"
      /></label>
      <label class="field"
        >结束日期<input v-model="dateTo" type="date" :min="dateFrom || undefined"
      /></label>
      <button type="button" class="btn-ghost" @click="reset">重置</button>
      <RouterLink v-if="taskId" to="/runs" class="btn-ghost">查看所有任务</RouterLink>
    </div>
    <div v-if="runs.length && !loading" class="toolbar">
      <label class="check"
        ><input
          type="checkbox"
          :checked="selected.length === runs.length"
          :indeterminate="selected.length > 0 && selected.length < runs.length"
          :disabled="deleting"
          @change="selected = selected.length === runs.length ? [] : runs.map((r) => r.id)"
        />全选本页</label
      >
      <span class="hint">共 {{ total }} 条 · 已选 {{ selected.length }} 条</span>
      <button
        type="button"
        :class="selected.length ? 'btn-danger' : 'btn-ghost'"
        :disabled="!selected.length || deleting"
        @click="deleteSelected"
      >
        {{ deleting ? '删除中…' : '删除所选' }}
      </button>
    </div>
    <p v-if="error" class="banner banner-danger" role="alert">{{ error }}</p>
    <LoadingSkeleton v-if="loading" />
    <EmptyState
      v-else-if="total === 0"
      title="没有运行记录"
      description="请检查筛选条件或任务的日志保留设置。"
      :icon="ScrollText"
      accent="orange"
    />
    <DataTable
      v-else
      :columns="columns"
      :rows="rows"
      :page="page"
      :page-size="PAGE_SIZE"
      :total="total"
      @page="goToPage"
    >
      <template #cell="{ row, column }">
        <input
          v-if="column.key === 'select'"
          v-model="selected"
          type="checkbox"
          :value="row.id"
          :disabled="deleting"
          :aria-label="'选择日志 ' + row.cells.name + ' ' + row.cells.time"
        />
        <RouterLink v-else-if="column.key === 'name'" :to="`/runs/${row.id}`">{{
          row.cells.name
        }}</RouterLink>
        <OutcomeBadge
          v-else-if="column.key === 'outcome'"
          :outcome="runById(row.id)?.outcome ?? null"
        />
        <span v-else>{{ row.cells[column.key] }}</span>
      </template>
    </DataTable>
  </ModulePageShell>
</template>

<style scoped>
.filters {
  display: flex;
  align-items: end;
  gap: 12px;
  flex-wrap: wrap;
}
.filters .field {
  min-width: 130px;
  max-width: 100%;
  flex: 1;
}
input[type='checkbox'] {
  accent-color: var(--sw-cyan);
  cursor: pointer;
  width: 16px;
  height: 16px;
}
</style>
