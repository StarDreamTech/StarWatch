<script setup lang="ts">
import { ref, shallowRef, watch, computed } from 'vue'
import { api, withQuery } from '@/lib/client'
import {
  metricDate,
  metricSeries,
  metricWindow,
  nearestPoint,
  type Sample,
} from '@/lib/metricSeries'

const props = defineProps<{ id: string; names: string[] }>()
const samples = shallowRef<Sample[]>([])
const error = ref('')
const loading = ref(false)
const hover = ref<{ name: string; index: number } | null>(null)
const ranges = [
  { months: 1, label: '近 1 个月' },
  { months: 3, label: '近 3 个月' },
  { months: 12, label: '近 1 年' },
  { months: 0, label: '全部' },
]
const period = ref(1)
const detailsPage = ref(new Map<string, number>())
const pageSize = 50
const batch = 2000

watch(
  [() => props.id, period],
  async ([id, months], _, cleanup) => {
    const controller = new AbortController()
    cleanup(() => controller.abort())
    hover.value = null
    samples.value = []
    detailsPage.value.clear()
    error.value = ''
    loading.value = true
    try {
      const range = metricWindow(months)
      const pages: Sample[][] = []
      for (let offset = 0; ; offset += batch) {
        const path = withQuery('/tasks/' + id + '/metrics', { ...range, limit: batch, offset })
        const rows = await api<Sample[]>(path, { signal: controller.signal })
        if (controller.signal.aborted) return
        pages.push(rows)
        if (rows.length < batch) break
      }
      samples.value = pages.reverse().flat()
    } catch (e) {
      if (!controller.signal.aborted) error.value = String(e)
    } finally {
      if (!controller.signal.aborted) loading.value = false
    }
  },
  { immediate: true },
)

const series = computed(() => props.names.map((name) => metricSeries(samples.value, name)))
const charts = computed(() =>
  series.value.map((chart) => {
    const { name, points } = chart
    const page = detailsPage.value.get(name) ?? 0
    const end = points.length - page * pageSize
    return {
      ...chart,
      current: points.at(hover.value?.name === name ? hover.value.index : -1),
      page,
      rows: points.slice(Math.max(0, end - pageSize), end).reverse(),
    }
  }),
)
function inspect(e: PointerEvent, chart: (typeof charts.value)[number]) {
  const rect = (e.currentTarget as SVGElement).getBoundingClientRect()
  const x = ((e.clientX - rect.left) / rect.width) * 400
  hover.value = { name: chart.name, index: nearestPoint(chart.points, x) }
}
</script>
<template>
  <section class="card form-card">
    <div class="toolbar">
      <h2>数值趋势</h2>
      <div class="periods" role="group" aria-label="曲线时间范围">
        <button
          v-for="range in ranges"
          :key="range.months"
          type="button"
          :aria-pressed="period === range.months"
          @click="period = range.months"
        >
          {{ range.label }}
        </button>
      </div>
    </div>
    <p class="hint">数值永久保留，切换时间范围只影响显示。</p>
    <p v-if="loading" class="hint" role="status">正在读取曲线…</p>
    <p v-else-if="error" class="banner banner-danger">{{ error }}</p>
    <div v-else class="metrics">
      <article v-for="chart in charts" :key="chart.name">
        <div class="toolbar">
          <strong>{{ chart.name }}</strong
          ><small v-if="chart.delta !== null"
            >最新较上次 {{ chart.delta > 0 ? '+' : '' }}{{ chart.delta.toLocaleString() }}</small
          >
        </div>
        <template v-if="chart.current">
          <div class="toolbar">
            <b>{{ chart.current.value.toLocaleString() }}</b
            ><small>{{ metricDate(chart.current.time) }}</small>
          </div>
          <svg
            viewBox="0 0 400 124"
            preserveAspectRatio="none"
            role="img"
            :aria-label="chart.name + '变化曲线'"
            @pointermove="inspect($event, chart)"
            @pointerleave="hover = null"
          >
            <path
              d="M8 11H392M8 61H392M8 111H392"
              stroke="var(--sw-border)"
              stroke-dasharray="4 4"
            />
            <polyline
              :points="chart.path"
              fill="none"
              stroke="currentColor"
              stroke-width="2.4"
              stroke-linejoin="round"
              vector-effect="non-scaling-stroke"
            />
            <circle :cx="chart.current.x" :cy="chart.current.y" r="4" fill="currentColor" />
          </svg>
          <div class="range">
            <span>{{ chart.startLabel }}</span
            ><span>{{ chart.min.toLocaleString() }} – {{ chart.max.toLocaleString() }}</span
            ><span>{{ chart.endLabel }}</span>
          </div>
          <p v-if="chart.points.length === 1" class="hint">
            此范围只有一个数据点，至少需要两次成功采集才能连成曲线。
          </p>
          <details>
            <summary class="hint">查看 {{ chart.points.length }} 个数据点</summary>
            <div v-if="chart.points.length > pageSize" class="toolbar">
              <button
                type="button"
                class="btn-ghost"
                :disabled="!chart.page"
                @click="detailsPage.set(chart.name, chart.page - 1)"
              >
                较新
              </button>
              <span class="hint"
                >{{ chart.page + 1 }} / {{ Math.ceil(chart.points.length / pageSize) }}</span
              >
              <button
                type="button"
                class="btn-ghost"
                :disabled="(chart.page + 1) * pageSize >= chart.points.length"
                @click="detailsPage.set(chart.name, chart.page + 1)"
              >
                更早
              </button>
            </div>
            <div v-for="(point, i) in chart.rows" :key="i" class="range">
              <span>{{ metricDate(point.time) }}</span
              ><span>{{ point.value.toLocaleString() }}</span>
            </div>
          </details>
        </template>
        <p v-else class="hint">
          {{
            period
              ? '此时间范围内没有采样，可切换「全部」查看历史。'
              : '还没有数值。点击「立即运行」采集第一个数据点。'
          }}
        </p>
      </article>
    </div>
  </section>
</template>
<style scoped>
.periods {
  display: flex;
  flex-wrap: wrap;
  gap: 3px;
  border-radius: 9px;
  padding: 3px;
  background: var(--sw-canvas);
}
.periods button {
  border-radius: 6px;
  padding: 6px 9px;
  color: var(--sw-muted);
  font-size: 13px;
}
.periods button:hover {
  color: var(--sw-ink);
}
.periods button[aria-pressed='true'] {
  color: var(--sw-ink);
  background: color-mix(in srgb, var(--sw-cyan) 15%, var(--sw-panel));
  font-weight: 600;
}
@media (max-width: 500px) {
  .periods button {
    padding: 6px;
    font-size: 12px;
  }
}

.metrics {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 310px), 1fr));
  gap: 14px;
}
article {
  padding: 14px;
  background: var(--sw-panel-elevated);
  border: 1px solid var(--sw-border);
  border-radius: 10px;
  min-width: 0;
  overflow-wrap: anywhere;
}
article b {
  font-size: 26px;
  font-variant-numeric: tabular-nums;
}
.range,
small {
  display: flex;
  justify-content: space-between;
  gap: 6px;
  font-size: 12px;
  color: var(--sw-muted);
}
svg {
  display: block;
  width: 100%;
  height: 130px;
  cursor: crosshair;
  color: var(--sw-cyan);
}
article:nth-child(even) svg {
  color: var(--sw-indigo);
}
details {
  margin-top: 10px;
  max-height: 180px;
  overflow: auto;
}
</style>
