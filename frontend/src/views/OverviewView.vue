<script setup lang="ts">
import { VBtn } from 'vuetify/components/VBtn'
import { VListItem } from 'vuetify/components/VList'
import {
  Activity,
  ArrowRight,
  Bell,
  CalendarClock,
  ChevronLeft,
  ChevronRight,
  Clock3,
  Gauge,
  Globe,
  HeartPulse,
  History,
  Layers,
  Pencil,
  Plus,
  RefreshCw,
  ScrollText,
  TriangleAlert,
  TrendingUp,
} from '@lucide/vue'
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import AppSelect from '@/components/common/AppSelect.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import LoadingSkeleton from '@/components/common/LoadingSkeleton.vue'
import OutcomeBadge from '@/components/common/OutcomeBadge.vue'
import TaskActivity from '@/components/common/TaskActivity.vue'
import TaskStatus from '@/components/common/TaskStatus.vue'
import { endpoint } from '@/lib/activity'
import { api, withQuery } from '@/lib/client'
import { LIST_POLL_MS, TASK_TYPE_LABEL, taskEditorPath, taskDetailPath } from '@/lib/constants'
import { displayLabel, displayZone, ianaZone, zoneLabel } from '@/lib/timezone'
import { formatDateTime, formatLatency, formatNumber } from '@/lib/format'
import { describeSchedule } from '@/lib/schedule'
import { useCatalogStore } from '@/stores/catalog'
import type { Page, RunSummary, Task, TaskType } from '@/types/api'

const catalog = useCatalogStore()
const tasks = ref<Task[]>([])
const recent = ref<RunSummary[]>([])
const loading = ref(true)
const refreshing = ref(false)
const taskError = ref(false)
const recentError = ref(false)
const updated = ref('')
// Preserve the directory selection when returning from a log or the full chart.
const navigation = useRouter().options.history
const saved = navigation.state.overview as
  { type: TaskType | ''; page: number; id: string } | undefined
const type = ref<TaskType | ''>(saved?.type ?? '')
const page = ref(saved?.page ?? 1)
const total = ref(0)
const pageSize = 6
const selectedId = ref(saved?.id ?? '')
const current = computed(() => tasks.value.find((t) => t.id === selectedId.value))
const icons = { page_change: Globe, api_check: HeartPulse, load_test: Gauge }
const options = [
  { value: '', label: '全部类型' },
  ...Object.entries(TASK_TYPE_LABEL).map(([value, label]) => ({ value, label })),
]
const stats = computed(() => [
  { label: '监控任务', value: catalog.stats?.tasks, icon: Layers, accent: 'cyan' },
  { label: '今日日志', value: catalog.stats?.runs_today, icon: Activity, accent: 'emerald' },
  { label: '今日变化', value: catalog.stats?.changed_today, icon: TrendingUp, accent: 'blue' },
  { label: '今日异常', value: catalog.stats?.problems_today, icon: TriangleAlert, accent: 'rose' },
])
let pending: AbortController | undefined
let timer = 0

async function load(refreshStats = false) {
  pending?.abort()
  pending = new AbortController()
  const { signal } = pending
  refreshing.value = true
  if (refreshStats) void catalog.refresh()
  const [list, logs] = await Promise.allSettled([
    api<Page<Task>>(
      withQuery('/tasks', {
        task_type: type.value,
        limit: pageSize,
        offset: (page.value - 1) * pageSize,
      }),
      { signal },
    ),
    api<Page<RunSummary>>(withQuery('/runs', { limit: 8 }), { signal }),
  ])
  if (signal.aborted) return
  taskError.value = list.status === 'rejected'
  recentError.value = logs.status === 'rejected'
  if (logs.status === 'fulfilled') recent.value = logs.value.items
  if (list.status === 'fulfilled') {
    total.value = list.value.total
    const lastPage = Math.max(1, Math.ceil(total.value / pageSize))
    if (page.value > lastPage) {
      page.value = lastPage
      return
    }
    tasks.value = list.value.items
    if (!current.value) selectedId.value = tasks.value[0]?.id ?? ''
  }
  if (!taskError.value && !recentError.value) updated.value = new Date().toISOString()
  refreshing.value = false
  loading.value = false
}

watch(type, () => {
  page.value = 1
})
watch([type, page], () => {
  tasks.value = []
  loading.value = true
  void load()
})
watch([type, page, selectedId], ([type, page, id]) => {
  navigation.replace(navigation.location, { overview: { type, page, id } })
})
onMounted(() => {
  void load()
  timer = window.setInterval(() => {
    if (!refreshing.value && !document.hidden) void load()
  }, LIST_POLL_MS)
})
onUnmounted(() => {
  pending?.abort()
  window.clearInterval(timer)
})
</script>

<template>
  <section class="page overview">
    <header class="page-actions flex flex-wrap items-center justify-between gap-3">
      <div class="flex flex-wrap items-center gap-x-4 gap-y-1">
        <h1 class="text-[22px] font-bold tracking-tight">监控总览</h1>
        <span class="sync flex items-center gap-1.5 text-xs text-muted">
          {{ displayLabel }}
          <span v-if="updated">· {{ formatDateTime(updated).split(' ').at(-1) }} 更新</span>
          <VBtn
            size="x-small"
            variant="text"
            icon
            :loading="refreshing"
            aria-label="刷新总览"
            title="刷新总览"
            @click="load(true)"
            ><RefreshCw :size="14"
          /></VBtn>
        </span>
      </div>
      <div class="flex flex-wrap gap-2">
        <VBtn class="inbox" to="/alerts"
          ><Bell :size="15" />未读通知 {{ formatNumber(catalog.stats?.unread_notifications) }}</VBtn
        >
        <VBtn color="primary" variant="flat" to="/pages/new"><Plus :size="16" />新建监控</VBtn>
      </div>
    </header>

    <div class="summary card grid grid-cols-4" aria-label="今日概况，按已保存的日志统计">
      <div
        v-for="stat in stats"
        :key="stat.label"
        :data-accent="stat.accent"
        class="summary-item flex items-center"
      >
        <div class="summary-icon"><component :is="stat.icon" :size="20" /></div>
        <div class="min-w-0">
          <p class="text-[13px] text-muted">{{ stat.label }}</p>
          <div class="flex flex-wrap items-baseline gap-x-2">
            <strong
              class="text-[25px] leading-tight font-semibold tabular-nums"
              :class="{ 'problem-count': stat.accent === 'rose' && stat.value }"
              >{{ formatNumber(stat.value) }}</strong
            >
            <span
              v-if="stat.accent === 'cyan' && catalog.stats"
              class="hidden text-xs text-muted xl:inline"
              >{{ catalog.stats.enabled }} 已启用</span
            >
          </div>
        </div>
      </div>
    </div>
    <div
      v-if="taskError || recentError"
      class="banner banner-danger flex flex-wrap items-center justify-between gap-2"
      role="alert"
    >
      <span>{{ taskError ? '任务列表' : '最近运行' }}刷新失败，请检查连接。</span>
      <VBtn size="small" @click="load(true)">重试</VBtn>
    </div>
    <LoadingSkeleton v-if="loading && !updated" :rows="6" />
    <EmptyState
      v-else-if="!loading && !tasks.length && !type && !taskError"
      title="添加第一个监控任务"
      description="从现有模板开始，或配置自己的请求。任务运行后，可在这里查看状态和趋势。"
      :icon="Activity"
      accent="cyan"
    >
      <VBtn color="primary" variant="flat" to="/pages/templates"
        >浏览监控模板<ArrowRight :size="15"
      /></VBtn>
    </EmptyState>
    <div v-else-if="!taskError || tasks.length" class="workspace grid min-w-0 gap-4">
      <section class="card directory min-w-0">
        <header class="flex flex-wrap items-center justify-between gap-2">
          <h2>
            任务列表 <span class="ml-1 text-sm font-normal text-muted">{{ total }}</span>
          </h2>
          <AppSelect
            v-model="type"
            :options="options"
            aria-label="按任务类型筛选"
            class="type-picker"
          />
        </header>
        <div v-if="!loading && tasks.length" class="task-choices">
          <VListItem
            v-for="task in tasks"
            :key="task.id"
            :active="selectedId === task.id"
            :aria-pressed="selectedId === task.id"
            rounded="lg"
            class="choice"
            role="button"
            @click="selectedId = task.id"
          >
            <div class="flex min-w-0 items-center gap-3">
              <component
                :is="icons[task.task_type]"
                :size="18"
                class="type-icon shrink-0"
                :aria-label="TASK_TYPE_LABEL[task.task_type]"
              />
              <div class="min-w-0 grow">
                <p class="truncate font-semibold" :title="task.name">{{ task.name }}</p>
                <p class="mt-1 truncate text-xs text-muted">
                  {{ describeSchedule(task.schedule.expression) }}
                </p>
              </div>
              <TaskStatus :task="task" />
            </div>
          </VListItem>
        </div>
        <AppSelect
          v-if="tasks.length"
          v-model="selectedId"
          :options="tasks.map((t) => ({ value: t.id, label: t.name }))"
          aria-label="查看监控任务"
          class="mobile-picker"
        />
        <div
          v-if="total > pageSize"
          class="pagination flex items-center justify-between border-t border-line px-2 pt-2 text-xs text-muted tabular-nums"
        >
          <VBtn
            icon
            variant="text"
            size="small"
            :disabled="loading || page === 1"
            aria-label="上一页任务"
            @click="page--"
            ><ChevronLeft :size="17"
          /></VBtn>
          {{ page }} / {{ Math.ceil(total / pageSize) }}
          <VBtn
            icon
            variant="text"
            size="small"
            :disabled="loading || page * pageSize >= total"
            aria-label="下一页任务"
            @click="page++"
            ><ChevronRight :size="17"
          /></VBtn>
        </div>
      </section>
      <LoadingSkeleton v-if="loading" />
      <article v-else-if="current" class="detail card grid min-w-0 content-start gap-4">
        <header class="flex flex-wrap items-center justify-between gap-x-4 gap-y-3">
          <div class="min-w-0 flex-1 basis-52">
            <div class="flex flex-wrap items-center gap-2.5">
              <h2 class="wrap-anywhere">{{ current.name }}</h2>
              <TaskStatus :task="current" />
            </div>
            <p
              class="mt-1.5 truncate text-[13px] text-muted"
              :title="endpoint(current.request.url)"
            >
              <span class="endpoint-type">{{ TASK_TYPE_LABEL[current.task_type] }} · </span
              >{{ endpoint(current.request.url) }}
            </p>
          </div>
          <div class="flex gap-2">
            <VBtn
              size="small"
              :to="{ path: '/runs', query: { task_id: current.id } }"
              aria-label="查看任务日志"
              title="查看任务日志"
              ><ScrollText :size="15" /><span>日志</span></VBtn
            >
            <VBtn
              size="small"
              :to="taskEditorPath(current.task_type, current.id)"
              aria-label="编辑任务"
              title="编辑任务"
              ><Pencil :size="15" /><span>编辑</span></VBtn
            >
          </div>
        </header>
        <div
          class="schedule-line flex flex-wrap items-center gap-x-5 gap-y-2 rounded-lg bg-canvas px-3 py-2.5 text-[13px] text-muted"
        >
          <span
            ><CalendarClock :size="15" />{{ describeSchedule(current.schedule.expression) }}
            <template
              v-if="
                current.schedule.kind === 'cron' &&
                ianaZone(current.schedule.timezone) !== displayZone
              "
              >{{ zoneLabel(current.schedule.timezone) }}</template
            >
          </span>
          <span v-if="current.last_run_at">
            <History :size="15" />上次运行 {{ formatDateTime(current.last_run_at) }}
          </span>
          <span
            ><Clock3 :size="15" />{{
              current.enabled ? '下次运行 ' + formatDateTime(current.next_run_at) : '已暂停自动运行'
            }}</span
          >
        </div>
        <TaskActivity :task="current" />
      </article>
      <div v-else class="card grid min-h-40 place-items-center text-sm text-muted">
        暂无{{ type ? TASK_TYPE_LABEL[type] : '' }}任务
      </div>
    </div>
    <section v-if="recent.length" class="card min-w-0 overflow-hidden">
      <header class="flex items-center justify-between px-5 py-3">
        <h2>最近运行</h2>
        <VBtn to="/runs" size="small" variant="text" color="primary"
          >全部记录<ArrowRight :size="14"
        /></VBtn>
      </header>
      <div v-for="run in recent" :key="run.id" class="recent-row">
        <time class="text-xs text-muted tabular-nums" :datetime="run.started_at">{{
          formatDateTime(run.started_at)
        }}</time>
        <RouterLink
          class="task-name truncate font-medium"
          :to="taskDetailPath(run.task_type, run.task_id)"
          >{{ run.task_name }}</RouterLink
        >
        <span class="run-type text-xs text-muted">{{ TASK_TYPE_LABEL[run.task_type] }}</span>
        <RouterLink class="run-link" :to="'/runs/' + run.id"
          ><OutcomeBadge :outcome="run.outcome"
        /></RouterLink>
        <span class="latency text-xs text-muted tabular-nums">{{
          formatLatency(run.latency_ms)
        }}</span>
        <RouterLink
          class="summary-link truncate text-[13px] text-muted"
          :title="run.summary"
          :to="'/runs/' + run.id"
          >{{ run.summary }}</RouterLink
        >
      </div>
    </section>
  </section>
</template>
<style scoped>
.overview {
  gap: 16px;
  container-type: inline-size;
}
.overview h2 {
  font-size: 16px;
  font-weight: 650;
}
.summary-item {
  padding: 17px 23px;
  gap: 14px;
  position: relative;
}
.summary-item + .summary-item::before {
  content: '';
  width: 1px;
  height: 50%;
  background: var(--sw-border);
  position: absolute;
  left: 0;
}
.summary-icon {
  display: grid;
  place-items: center;
  width: 40px;
  height: 40px;
  border-radius: 13px;
  color: var(--accent);
  background: color-mix(in srgb, var(--accent) 11%, transparent);
}
.problem-count {
  color: var(--sw-bad-text);
}
.workspace {
  grid-template-columns: clamp(278px, 29%, 360px) minmax(0, 1fr);
}
.directory {
  padding: 10px;
  align-self: start;
}
.directory header {
  padding: 4px 6px 12px;
}
.type-picker {
  flex: 0 0 122px;
}
.task-choices {
  display: grid;
  gap: 4px;
  margin-bottom: 6px;
}
.choice {
  padding: 12px;
  color: var(--sw-ink);
  min-height: 66px;
}
.choice .type-icon {
  color: var(--sw-muted);
}
.choice.v-list-item--active {
  background: color-mix(in srgb, var(--sw-plot) 10%, transparent);
}
.choice.v-list-item--active .type-icon {
  color: var(--sw-plot);
}
.choice :deep(.v-list-item__overlay) {
  opacity: 0;
}
.choice:hover:not(.v-list-item--active) {
  background: var(--sw-panel-elevated);
}
.mobile-picker {
  display: none;
}
.detail {
  padding: 21px 23px;
}
.detail h2 {
  font-size: 19px;
}
.schedule-line span {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
}
.schedule-line svg {
  color: var(--sw-accent-text);
}
.recent-row {
  display: grid;
  grid-template-columns: 118px minmax(0, 1fr) 78px 92px 78px minmax(0, 1.4fr);
  gap: 12px;
  align-items: center;
  border-top: 1px solid var(--sw-border);
  padding: 12px 20px;
}
.recent-row:hover {
  background: var(--sw-panel-elevated);
}
.task-name {
  color: var(--sw-ink);
}
.recent-row a:hover {
  color: var(--sw-accent-text);
  text-decoration: underline;
}
@container (max-width:880px) {
  .workspace {
    grid-template-columns: minmax(0, 1fr);
  }
  .directory {
    display: grid;
    grid-template-columns: 1fr minmax(0, 1fr);
    gap: 10px;
  }
  .directory header {
    padding: 0;
  }
  .pagination {
    grid-column: 1/-1;
  }
  .task-choices {
    display: none;
  }
  .mobile-picker {
    display: grid;
  }
  .summary-item {
    padding: 14px;
    gap: 10px;
  }
  .summary-icon {
    width: 34px;
    height: 34px;
    border-radius: 10px;
  }
  .recent-row {
    grid-template-columns: minmax(0, 1fr) auto auto;
    gap: 5px 12px;
  }
  .task-name {
    grid-column: 1;
    grid-row: 1;
  }
  .run-link {
    grid-row: 1;
    grid-column: 3;
    justify-self: end;
  }
  .recent-row time {
    grid-row: 2;
    grid-column: 1;
  }
  .run-type {
    display: none;
  }
  .latency {
    grid-row: 1;
    grid-column: 2;
  }
  .summary-link {
    grid-column: 2/-1;
    grid-row: 2;
    max-width: 34vw;
  }
}
@container (max-width:600px) {
  .inbox {
    display: none;
  }
  .page-actions > div:first-child {
    flex: 1 1 160px;
  }
  .sync {
    column-gap: 4px;
    flex-wrap: wrap;
  }
  .directory {
    grid-template-columns: 120px minmax(0, 1fr);
    padding: 10px;
    gap: 6px;
  }
  .directory h2 {
    display: none;
  }
  .type-picker {
    flex: 1;
  }
  .pagination {
    justify-content: center;
    padding: 0;
    gap: 12px;
    border: 0;
    margin-block: -2px -6px;
  }
  .summary-item {
    padding: 10px 0;
    justify-content: center;
    text-align: center;
  }
  .summary-item strong {
    width: 100%;
    font-size: 19px;
    overflow-wrap: anywhere;
  }
  .summary-icon {
    display: none;
  }
  .summary-item p {
    font-size: 12px;
  }
  .detail {
    padding: 14px;
  }
  .detail header > div:first-child {
    flex-basis: 148px;
  }
  .detail > header .v-btn {
    width: 36px;
    min-width: 0;
    height: 36px;
    padding: 0;
  }
  .detail > header .v-btn span,
  .endpoint-type {
    display: none;
  }
  .schedule-line {
    font-size: 12px;
    gap: 6px 14px;
  }
  .recent-row {
    padding: 12px 14px;
  }
}
</style>
