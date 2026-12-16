<script setup lang="ts">
import { ChartSpline, ChevronDown, ChevronLeft, ChevronRight, Table2 } from '@lucide/vue'
import { computed, ref, shallowRef, watch } from 'vue'
import { VBtn } from 'vuetify/components/VBtn'
import { VTable } from 'vuetify/components/VTable'
import { resultGroup } from '@/lib/activity'
import { OUTCOME_LABEL } from '@/lib/constants'
import { displayZone, displayLabel } from '@/lib/timezone'
import { api, withQuery } from '@/lib/client'
import { formatNumber } from '@/lib/format'
import { metricDate, metricSeries, metricWindow, type Sample } from '@/lib/metricSeries'
import type { Task } from '@/types/api'
import TrendPlot from './TrendPlot.vue'
import LoadingSkeleton from './LoadingSkeleton.vue'

const props = defineProps<{
  task: Pick<Task, 'id' | 'enabled' | 'last_run_at' | 'last_outcome' | 'running'>
  names: string[]
  readonly?: boolean
}>()
const history = shallowRef<Sample[]>([])
const samples = computed(() =>
  history.value.filter((row) =>
    props.names.some((name) => Number.isSafeInteger(row.metrics[name])),
  ),
)
const error = ref('')
const loading = ref(true)
const ranges = [
  { months: 1, label: '近 1 个月' },
  { months: 3, label: '近 3 个月' },
  { months: 12, label: '近 1 年' },
  { months: 0, label: '全部' },
]
const period = ref(1)
const expanded = ref(false)
const page = ref(1)
const retry = ref(0)
const pageSize = 50
const batch = 2000
// The scheduler writes last_run_at when acquiring the lock, before samples are available.
const completed = computed<string | null>((previous) =>
  props.task.running ? (previous ?? null) : props.task.last_run_at,
)

watch(
  [() => props.task.id, period, displayZone, completed, retry],
  async ([id, months, zone], previous, cleanup) => {
    const controller = new AbortController()
    cleanup(() => controller.abort())
    if (previous[0] !== id || previous[1] !== months || previous[2] !== zone) {
      history.value = []
      page.value = 1
    }
    error.value = ''
    loading.value = true
    try {
      const range = metricWindow(months)
      const pages: Sample[][] = []
      for (let offset = 0; ; offset += batch) {
        const path = withQuery(
          (props.readonly ? '/public/tasks/' : '/tasks/') + encodeURIComponent(id) + '/metrics',
          { ...range, limit: batch, offset },
        )
        const rows = await api<Sample[]>(path, { signal: controller.signal })
        if (controller.signal.aborted) return
        pages.push(rows)
        if (rows.length < batch) break
      }
      history.value = pages.reverse().flat()
    } catch (e) {
      if (!controller.signal.aborted) error.value = String(e)
    } finally {
      if (!controller.signal.aborted) loading.value = false
    }
  },
  { immediate: true },
)

const charts = computed(() => props.names.map((name) => metricSeries(samples.value, name)))
const totalPages = computed(() => Math.ceil(samples.value.length / pageSize))
watch(totalPages, (count) => {
  page.value = Math.max(1, Math.min(page.value, count))
})
const rows = computed(() => {
  const end = samples.value.length - (page.value - 1) * pageSize
  return samples.value.slice(Math.max(0, end - pageSize), end).reverse()
})
const waiting = computed(() => !props.task.last_outcome && !samples.value.length)
const emptyTitle = computed(() => {
  if (props.task.running) return waiting.value ? '正在首次采集' : '正在采集'
  if (waiting.value) return '等待首次采集'
  const outcome = props.task.last_outcome
  if (outcome && resultGroup(outcome) === 'problem') return '最近一次采集' + OUTCOME_LABEL[outcome]
  return period.value ? '这段时间没有数据' : '还没有采集到数值'
})
</script>
<template>
  <section class="trends grid min-w-0 gap-4" aria-label="数值趋势" :aria-busy="loading">
    <header class="flex flex-wrap items-center justify-between gap-2">
      <h2 class="flex items-center gap-2 text-base font-semibold">
        <ChartSpline :size="18" class="text-[var(--sw-accent-text)]" />数值趋势
      </h2>
      <div
        v-if="!waiting"
        class="periods card flex items-center gap-1 p-1"
        role="group"
        aria-label="曲线时间范围"
      >
        <VBtn
          v-for="range in ranges"
          :key="range.months"
          :variant="period === range.months ? 'tonal' : 'text'"
          :color="period === range.months ? 'primary' : undefined"
          size="small"
          :aria-pressed="period === range.months"
          @click="period = range.months"
          >{{ range.label }}</VBtn
        >
      </div>
    </header>
    <div
      v-if="error"
      role="alert"
      class="banner banner-danger flex items-center justify-between gap-2"
    >
      {{ error }}
      <VBtn size="small" @click="retry++">重试</VBtn>
    </div>
    <LoadingSkeleton v-if="loading && !samples.length" :rows="5" />
    <div
      v-else-if="!error && !samples.length"
      class="card flex flex-col items-center gap-3 px-5 py-10 text-center"
    >
      <div class="waiting-icon grid size-12 place-items-center rounded-2xl">
        <ChartSpline :size="25" />
      </div>
      <h3 class="text-lg font-semibold" role="status">{{ emptyTitle }}</h3>
      <div class="flex flex-wrap justify-center gap-2">
        <span
          v-for="name in names"
          :key="name"
          class="metric-name rounded-lg bg-canvas px-3 py-1.5 text-sm font-medium wrap-anywhere"
          >{{ name }}</span
        >
      </div>
      <p v-if="task.running" class="text-sm text-muted">采集完成后会自动更新。</p>
      <p v-else-if="readonly" class="text-sm text-muted">公开页面只展示已采集的数据。</p>
      <p v-else-if="waiting" class="text-sm text-muted">
        {{
          task.enabled
            ? '可以等待下次运行，或点击「立即采集」。'
            : '自动运行已暂停，可以点击「立即采集」。'
        }}
      </p>
      <p
        v-else-if="task.last_outcome && resultGroup(task.last_outcome) === 'problem'"
        class="text-sm text-muted"
      >
        任务已保存。请查看运行日志了解原因，或点击「立即采集」重试。
      </p>
      <VBtn v-else-if="period" color="primary" variant="tonal" @click="period = 0"
        >查看全部历史</VBtn
      >
      <p v-else class="text-sm text-muted">请在运行日志中查看最近一次采集结果。</p>
    </div>
    <template v-else-if="samples.length">
      <div class="charts grid min-w-0 items-start gap-4">
        <article
          v-for="chart in charts"
          :key="chart.name"
          class="card grid min-w-0 gap-3 p-4 md:p-5"
        >
          <header class="flex flex-wrap items-center justify-between gap-2">
            <h3 class="metric-name text-base font-semibold wrap-anywhere">{{ chart.name }}</h3>
            <span class="text-xs text-muted">{{ formatNumber(chart.points.length) }} 个数据点</span>
          </header>
          <TrendPlot
            v-if="chart.points.length"
            :chart="chart"
            :label="chart.name"
            :hide-hint="samples.length === 1"
          />
          <p v-else class="text-sm text-muted">该字段在所选时间内没有数据。</p>
        </article>
      </div>
      <p v-if="samples.length === 1" class="text-sm text-muted">
        已记录 1 次采集结果，再采集一次即可查看变化曲线。
      </p>
      <section class="card min-w-0 overflow-hidden">
        <VBtn
          class="disclosure"
          variant="text"
          block
          :aria-expanded="expanded"
          @click="expanded = !expanded"
        >
          <Table2 :size="16" />采集明细
          <span class="ml-1 text-xs font-normal text-muted"
            >共 {{ formatNumber(samples.length) }} 次</span
          >
          <ChevronDown :size="16" class="ml-auto" :class="{ 'rotate-180': expanded }" />
        </VBtn>
        <template v-if="expanded">
          <VTable density="compact" class="border-t border-line text-sm tabular-nums">
            <thead>
              <tr>
                <th>
                  采集时间<span class="zone">{{ displayLabel }}</span>
                </th>
                <th v-for="name in names" :key="name">{{ name }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(row, i) in rows" :key="i">
                <td>{{ metricDate(Date.parse(row.started_at)) }}</td>
                <td v-for="name in names" :key="name">{{ formatNumber(row.metrics[name]) }}</td>
              </tr>
            </tbody>
          </VTable>
          <div v-if="totalPages > 1" class="pager border-t border-line">
            <VBtn size="small" :disabled="page === 1" @click="page--"
              ><ChevronLeft :size="14" />较新</VBtn
            >
            <span class="text-xs">{{ page }} / {{ totalPages }}</span>
            <VBtn size="small" :disabled="page >= totalPages" @click="page++"
              >更早<ChevronRight :size="14"
            /></VBtn>
          </div>
        </template>
      </section>
    </template>
  </section>
</template>
<style scoped>
.trends {
  --plot-height: clamp(145px, 20vh, 226px);
  container-type: inline-size;
}
.charts {
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 350px), 1fr));
}
.periods .v-btn {
  min-width: 0;
  padding-inline: 12px;
}
.metric-name {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}
.metric-name::before {
  content: '';
  flex: none;
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: var(--plot-color, var(--sw-plot));
}
article:nth-child(even),
span.metric-name:nth-child(even) {
  --plot-color: var(--sw-indigo);
}
.waiting-icon {
  color: var(--sw-accent-text);
  background: color-mix(in srgb, var(--sw-cyan) 11%, transparent);
}
.disclosure {
  height: 52px;
}
.disclosure :deep(.v-btn__content) {
  width: 100%;
  gap: 9px;
}
th,
td {
  white-space: nowrap;
}
th:not(:first-child),
td:not(:first-child) {
  text-align: right;
}
@container (width > 510px) {
  .zone::before {
    content: ' · ';
  }
}
@container (max-width: 510px) {
  .v-table :is(th, td) {
    padding-inline: 8px;
    font-size: 12px;
  }
  .zone {
    display: block;
    font-size: 11px;
    color: var(--sw-muted);
  }
  .periods {
    width: 100%;
  }
  .periods .v-btn {
    flex: auto;
    padding-inline: 2px;
  }
}
</style>
