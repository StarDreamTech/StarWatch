<script setup lang="ts">
import { Activity, ChartSpline, ArrowUpRight } from '@lucide/vue'
import { VBtn } from 'vuetify/components/VBtn'
import { computed, ref, shallowRef, watch } from 'vue'
import { RouterLink } from 'vue-router'
import AppSelect from './AppSelect.vue'
import TrendPlot from './TrendPlot.vue'
import { historyLimit, metricNames, resultGroup, summarizeHistory } from '@/lib/activity'
import { api, withQuery } from '@/lib/client'
import { OUTCOME_LABEL, taskDetailPath } from '@/lib/constants'
import { formatDateTime, formatLatency } from '@/lib/format'
import { metricSeries, type Sample } from '@/lib/metricSeries'
import type { Page, RunPoint, Task, TaskActivityData } from '@/types/api'

const props = defineProps<{ task: Task; data?: TaskActivityData; initialMetric?: string }>()
const runs = shallowRef<RunPoint[]>([])
const samples = shallowRef<Sample[]>([])
const loading = ref(true)
const logError = ref(false)
const sampleError = ref(false)
const inspected = ref('')
const tapped = ref('')
const metric = ref('')
const categories = { normal: '正常', changed: '变化', problem: '异常' }
const history = computed(() => summarizeHistory(runs.value))
const selectedRun = computed(() =>
  runs.value.find((r) => r.id === (inspected.value || tapped.value)),
)
const names = computed(() => metricNames(props.task))
const options = computed(() => [
  ...names.value.map((name) => ({ label: name, value: name })),
  { label: '响应耗时', value: '' },
])
const chart = computed(() =>
  metric.value
    ? metricSeries(samples.value, metric.value)
    : metricSeries(history.value.latency, 'ms'),
)

watch(
  () => [props.task, props.data] as const,
  async ([task, data], before, cleanup) => {
    const previous = before?.[0]
    const controller = new AbortController()
    const { signal } = controller
    cleanup(() => controller.abort())
    if (task.id !== previous?.id) {
      runs.value = []
      samples.value = []
      loading.value = true
      inspected.value = ''
      tapped.value = ''
      metric.value = props.initialMetric ?? names.value[0] ?? ''
    } else if (metric.value && !names.value.includes(metric.value)) {
      metric.value = names.value[0] ?? ''
    }
    if (data) {
      logError.value = sampleError.value = false
      runs.value = data.runs
      samples.value = data.samples
      loading.value = false
      return
    }
    // The overview and detail page can load a single task without the list.
    const [logs, values] = await Promise.allSettled([
      api<Page<RunPoint>>(withQuery('/runs', { task_id: task.id, limit: historyLimit }), {
        signal,
      }),
      names.value.length
        ? api<Sample[]>(withQuery('/tasks/' + task.id + '/metrics', { limit: historyLimit }), {
            signal,
          })
        : [],
    ])
    if (signal.aborted) return
    logError.value = logs.status === 'rejected'
    sampleError.value = values.status === 'rejected'
    runs.value = logs.status === 'fulfilled' ? logs.value.items : []
    samples.value = values.status === 'fulfilled' ? values.value : []
    loading.value = false
  },
  { immediate: true },
)

function runLabel(run: RunPoint) {
  return [
    formatDateTime(run.started_at),
    OUTCOME_LABEL[run.outcome],
    ...(run.status_code ? ['HTTP ' + run.status_code] : []),
    formatLatency(run.latency_ms),
  ].join(' · ')
}

function focusRun(event: KeyboardEvent, index: number) {
  const link = event.currentTarget as HTMLElement
  const target = link.parentElement?.querySelectorAll('a')[index]
  if (target instanceof HTMLElement) target.focus()
}

// On touchscreens, preview the narrow cell before following its log link.
function previewTouch(event: MouseEvent, id: string) {
  if (event instanceof PointerEvent && event.pointerType === 'touch') {
    event.preventDefault()
    tapped.value = id
  } else {
    tapped.value = ''
  }
}
</script>

<template>
  <div v-if="loading" class="grid min-h-40 place-items-center text-sm text-muted" role="status">
    正在读取运行记录…
  </div>
  <div v-else class="activity grid min-w-0 gap-4">
    <div class="grid min-w-0 gap-2.5">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <h3 class="flex items-center gap-2 font-semibold">
          <Activity :size="16" />运行记录
          <span v-if="!logError" class="font-normal text-xs text-muted"
            ><span class="caption">最近保存的 </span>{{ runs.length }} 条</span
          >
        </h3>
        <div
          v-if="runs.length"
          class="flex flex-wrap items-center gap-3 text-xs text-muted tabular-nums"
        >
          <span
            v-for="(label, group) in categories"
            :key="group"
            :data-result="group"
            class="legend"
            >{{ label }} {{ history.counts[group] }}</span
          >
        </div>
      </div>
      <p v-if="logError" class="hint" role="alert">暂时无法加载运行记录。</p>
      <template v-else-if="runs.length">
        <div
          class="beats"
          role="group"
          aria-label="已保存的运行记录，从旧到新，左右键切换，回车查看详情"
        >
          <span v-for="n in historyLimit - runs.length" :key="n" aria-hidden="true" />
          <RouterLink
            v-for="(run, i) in history.runs"
            :key="run.id"
            :to="'/runs/' + run.id"
            :aria-label="runLabel(run)"
            :tabindex="i === runs.length - 1 ? 0 : -1"
            :data-result="resultGroup(run.outcome)"
            :class="{ inspected: selectedRun?.id === run.id }"
            @click.capture="previewTouch($event, run.id)"
            @pointerenter="inspected = run.id"
            @pointerleave="inspected = ''"
            @focus="inspected = run.id"
            @blur="inspected = ''"
            @keydown.left.prevent="focusRun($event, i - 1)"
            @keydown.right.prevent="focusRun($event, i + 1)"
          />
        </div>
        <div
          class="flex flex-wrap items-center justify-between gap-x-2 text-xs tabular-nums text-muted"
        >
          <template v-if="selectedRun">
            <span>{{ runLabel(selectedRun) }}</span>
            <RouterLink
              v-if="tapped === selectedRun.id"
              :to="'/runs/' + selectedRun.id"
              class="inspect-link"
              >查看详情<ArrowUpRight :size="13"
            /></RouterLink>
            <span v-else>点击查看详情</span>
          </template>
          <template v-else>
            <span v-if="runs.length > 1">{{ formatDateTime(history.runs[0].started_at) }}</span>
            <span class="ml-auto">{{ formatDateTime(runs[0].started_at) }}</span>
          </template>
        </div>
      </template>
      <p v-else class="hint">
        {{ task.last_run_at ? '暂无保留的运行记录。' : '首次运行后，保留的记录会显示在这里。' }}
      </p>
    </div>
    <section class="grid min-w-0 gap-2 border-t border-line pt-4">
      <header class="flex flex-wrap items-center justify-between gap-2">
        <h3
          class="flex items-center gap-2 font-semibold"
          :class="{ 'metric-heading': names.length }"
        >
          <span class="inline-flex items-center gap-2"
            ><ChartSpline :size="16" />{{ metric ? '数值趋势' : '响应耗时' }}</span
          >
          <RouterLink
            v-if="metric"
            class="inspect-link"
            :to="taskDetailPath(task.task_type, task.id)"
            >完整曲线<ArrowUpRight :size="13"
          /></RouterLink>
          <small v-else-if="names.length" class="text-xs font-normal text-muted"
            >{{ chart.points.length }} 个数据点</small
          >
        </h3>
        <AppSelect
          v-if="options.length > 3 || names.some((name) => name.length > 8)"
          v-model="metric"
          class="max-w-48"
          :options="options"
          aria-label="趋势指标"
        />
        <div
          v-else-if="names.length"
          role="group"
          aria-label="趋势指标"
          class="metrics flex flex-wrap gap-0.5 rounded-lg bg-canvas p-0.5"
        >
          <VBtn
            v-for="option in options"
            :key="option.value"
            size="small"
            :aria-pressed="metric === option.value"
            :variant="metric === option.value ? 'tonal' : 'text'"
            :color="metric === option.value ? 'primary' : undefined"
            @click="metric = option.value"
            >{{ option.label }}</VBtn
          >
        </div>
        <span v-else class="text-xs text-muted">{{ chart.points.length }} 个数据点</span>
      </header>
      <p v-if="metric ? sampleError : logError" role="alert" class="hint">趋势数据暂时无法加载。</p>
      <TrendPlot
        v-else-if="chart.points.length"
        :key="metric"
        :chart="chart"
        :unit="metric ? undefined : 'ms'"
        :label="metric || '响应耗时'"
      />
      <div
        v-else
        class="grid min-h-28 place-items-center rounded-lg bg-canvas px-3 text-sm text-muted"
      >
        {{ metric ? '还没有该字段的整数样本。' : '暂无已记录的响应耗时。' }}
      </div>
    </section>
  </div>
</template>

<style scoped>
.activity {
  --plot-height: 146px;
  container-type: inline-size;
}
h3 svg,
.inspect-link {
  color: var(--sw-accent-text);
}
.inspect-link {
  display: inline-flex;
  align-items: center;
  font-weight: 500;
  font-size: 12px;
}
.inspect-link:hover {
  text-decoration: underline;
}
[data-result='normal'] {
  --result: var(--sw-good);
}
[data-result='changed'] {
  --result: var(--sw-change);
}
[data-result='problem'] {
  --result: var(--sw-bad);
}
.legend {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}
.legend::before {
  content: '';
  background: var(--result);
  height: 7px;
  width: 7px;
  border-radius: 50%;
}
.beats {
  display: flex;
  height: 32px;
}
.beats > * {
  flex: 1;
  min-width: 0;
  padding-inline: 1.5px;
  border-radius: 5px;
}
.beats > *::before {
  content: '';
  display: block;
  height: 100%;
  background: var(--result, var(--sw-border));
  border-radius: 4px;
  transition: transform 140ms ease;
}
.beats a.inspected::before {
  transform: scaleY(1.2);
  box-shadow: 0 2px 8px color-mix(in srgb, var(--result) 30%, transparent);
}
.metrics .v-btn {
  padding-inline: 10px;
  min-width: 0;
}
@container (max-width: 480px) {
  .caption,
  .metric-heading span {
    display: none;
  }
  .metric-heading {
    order: 1;
  }
  .inspect-link {
    min-height: 26px;
  }
  .beats > * {
    padding-inline: 1px;
  }
  .metrics .v-btn {
    padding-inline: 7px;
  }
}
</style>
