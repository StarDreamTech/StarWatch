<script setup lang="ts">
import DataTablePager from '@/components/common/data-table/DataTablePager.vue'
import { VCheckboxBtn } from 'vuetify/components/VCheckbox'
import { VBtn } from 'vuetify/components/VBtn'
import { useDate } from 'vuetify'
import { VDateInput } from 'vuetify/components/VDateInput'
import { VTextField } from 'vuetify/components/VTextField'
import AppSelect from '@/components/common/AppSelect.vue'
import { ScrollText } from '@lucide/vue'
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { VDataTable } from 'vuetify/components/VDataTable'
import EmptyState from '@/components/common/EmptyState.vue'
import LoadingSkeleton from '@/components/common/LoadingSkeleton.vue'
import ModulePageShell from '@/components/common/ModulePageShell.vue'
import OutcomeBadge from '@/components/common/OutcomeBadge.vue'
import { ApiError, api, withQuery } from '@/lib/client'
import { LIST_POLL_MS, OUTCOME_LABEL, PAGE_SIZE, TASK_TYPE_LABEL } from '@/lib/constants'
import { dateBoundary, displayZone, displayLabel } from '@/lib/timezone'
import { formatDateTime, formatLatency } from '@/lib/format'
import { moduleById } from '@/lib/navigation'
import { useUiStore } from '@/stores/ui'
import { useCatalogStore } from '@/stores/catalog'
import type { Outcome, Page, RunSummary } from '@/types/api'

const runs = ref<RunSummary[]>([])
const ui = useUiStore()
const catalog = useCatalogStore()
const keyword = ref('')
// The picker returns a local calendar date. Keep the day intact until dateBoundary
// resolves midnight in the account time zone, which can differ from the browser's.
const calendar = useDate()
const dateFrom = ref<Date | null>(null)
const dateTo = ref<Date | null>(null)

const selected = ref<string[]>([])
const deleting = ref(false)
let version = 0
let debounce = 0

const total = ref(0)
const page = ref(1)
const pageSize = ref(PAGE_SIZE)
const outcome = ref<Outcome | ''>('')
const loading = ref(true)
const error = ref('')
const current = moduleById('runs')
const route = useRoute()
const taskId = computed(() => (typeof route.query.task_id === 'string' ? route.query.task_id : ''))
let timer = 0

const columns = [
  { key: 'select', title: '选择', sortable: false },
  { key: 'started_at', title: '开始时间', nowrap: true },
  { key: 'task_name', title: '任务' },
  { key: 'task_type', title: '类型', sortable: false, nowrap: true },
  { key: 'outcome', title: '结果', sortable: false, nowrap: true },
  { key: 'status_code', title: '状态码', sortable: false, nowrap: true },
  { key: 'latency_ms', title: '耗时', sortable: false, nowrap: true },
  { key: 'expires_at', title: '响应正文', sortable: false, nowrap: true },
  { key: 'summary', title: '摘要', sortable: false },
]

async function load() {
  const currentVersion = ++version
  error.value = ''
  const start =
    dateFrom.value && calendar.isValid(dateFrom.value) ? calendar.toISO(dateFrom.value) : ''
  const end = dateTo.value && calendar.isValid(dateTo.value) ? calendar.toISO(dateTo.value) : ''
  if (start && end && end < start) {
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
        since: dateBoundary(start),
        until: dateBoundary(end, true),
        outcome: outcome.value || undefined,
        limit: pageSize.value,
        offset: (page.value - 1) * pageSize.value,
      }),
    )
    if (currentVersion !== version || selected.value.length) return
    if (!result.items.length && page.value > 1) {
      page.value = Math.max(1, Math.ceil(result.total / pageSize.value))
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

function goToPage(next: number, size: number) {
  pageSize.value = size
  selected.value = []
  page.value = next
  loading.value = true
  void load()
}

watch([outcome, taskId, keyword, dateFrom, dateTo, displayZone], () => {
  version++
  selected.value = []
  loading.value = true
  window.clearTimeout(debounce)
  debounce = window.setTimeout(() => goToPage(1, pageSize.value), 250)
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
  dateFrom.value = dateTo.value = null
  keyword.value = outcome.value = ''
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
</script>

<template>
  <ModulePageShell
    :title="current.name"
    :description="$route.meta.description"
    :icon="current.icon"
    :accent="current.accent"
  >
    <p class="hint">运行时间和日期筛选均使用 {{ displayLabel }}</p>
    <div
      class="grid min-w-0 grid-cols-2 items-end gap-3 min-[1100px]:grid-cols-[repeat(4,minmax(0,1fr))_auto]"
    >
      <label class="field"
        >任务名称<VTextField
          v-model="keyword"
          maxlength="100"
          type="search"
          placeholder="搜索任务名称"
      /></label>
      <label class="field">
        结果
        <AppSelect
          v-model="outcome"
          aria-label="运行结果"
          :options="[
            { value: '', label: '全部' },
            ...Object.entries(OUTCOME_LABEL).map(([value, label]) => ({ value, label })),
          ]"
        />
      </label>
      <div class="field">
        开始日期
        <VDateInput v-model="dateFrom" aria-label="开始日期" :max="dateTo ?? undefined" />
      </div>
      <div class="field">
        结束日期
        <VDateInput v-model="dateTo" aria-label="结束日期" :min="dateFrom ?? undefined" />
      </div>
      <div class="col-span-2 flex flex-wrap gap-2 min-[1100px]:col-span-1">
        <VBtn type="button" @click="reset">重置</VBtn>
        <VBtn v-if="taskId" to="/runs">查看所有任务</VBtn>
      </div>
    </div>
    <div v-if="runs.length && !loading" class="toolbar">
      <VCheckboxBtn
        label="全选本页"
        :model-value="selected.length === runs.length"
        :indeterminate="selected.length > 0 && selected.length < runs.length"
        :disabled="deleting"
        @update:model-value="selected = $event ? runs.map((r) => r.id) : []"
      />
      <span class="hint">共 {{ total }} 条 · 已选 {{ selected.length }} 条</span>
      <VBtn
        type="button"
        variant="flat"
        color="error"
        :disabled="!selected.length || deleting"
        @click="deleteSelected"
      >
        {{ deleting ? '删除中…' : '删除所选' }}
      </VBtn>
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
    <section v-else class="card overflow-hidden">
      <VDataTable
        :headers="columns"
        :items="runs"
        :items-per-page="-1"
        :mobile-breakpoint="960"
        hide-default-footer
        density="compact"
        class="run-table wrap-anywhere"
      >
        <template #[`item.select`]="{ item }">
          <VCheckboxBtn
            v-model="selected"
            :value="item.id"
            :disabled="deleting"
            :aria-label="'选择日志 ' + item.task_name + ' ' + formatDateTime(item.started_at)"
          />
        </template>
        <template #[`item.started_at`]="{ item }">{{ formatDateTime(item.started_at) }}</template>
        <template #[`item.task_name`]="{ item }">
          <RouterLink :to="`/runs/${item.id}`">{{ item.task_name }}</RouterLink>
        </template>
        <template #[`item.task_type`]="{ item }">{{ TASK_TYPE_LABEL[item.task_type] }}</template>
        <template #[`item.outcome`]="{ item }"
          ><OutcomeBadge :outcome="item.outcome" /><span
            v-if="item.recovered"
            class="ml-1 text-xs text-muted"
            >补录</span
          ></template
        >
        <template #[`item.status_code`]="{ item }">{{ item.status_code ?? '—' }}</template>
        <template #[`item.latency_ms`]="{ item }">{{ formatLatency(item.latency_ms) }}</template>
        <template #[`item.expires_at`]="{ item }">
          {{
            !item.body_retained
              ? '未留存'
              : item.expires_at
                ? new Date(item.expires_at).toLocaleDateString('zh-CN', { timeZone: displayZone }) +
                  ' 到期'
                : '永久'
          }}
        </template>
      </VDataTable>
      <DataTablePager
        :total="total"
        :page="page"
        :page-size="pageSize"
        :loading="loading"
        @change="goToPage"
      />
    </section>
  </ModulePageShell>
</template>
<style scoped>
.run-table :deep(.v-data-table__tr--mobile td) {
  grid-template-columns: 84px minmax(0, 1fr);
}
.run-table :deep(.v-data-table__td-title) {
  color: var(--sw-muted);
}
.run-table :deep(.v-data-table__td-value .v-checkbox-btn) {
  justify-content: flex-end;
}
.run-table :deep(.v-data-table__td-value) {
  white-space: normal;
}
</style>
