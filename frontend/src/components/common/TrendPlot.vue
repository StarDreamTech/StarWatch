<script setup lang="ts">
import { computed, ref, useId, watch } from 'vue'
import { metricDate, nearestPoint, type metricSeries } from '@/lib/metricSeries'
import { formatNumber } from '@/lib/format'

const props = defineProps<{
  chart: ReturnType<typeof metricSeries>
  label: string
  unit?: string
  hideHint?: boolean
}>()
const area = useId()
const hover = ref<number>()
const index = computed(() => hover.value ?? props.chart.points.length - 1)
const point = computed(() => props.chart.points[index.value])
const first = computed(() => props.chart.points[0])
const last = computed(() => props.chart.points.at(-1))
const flat = computed(() => props.chart.max === props.chart.min)
watch(
  () => props.chart,
  (chart, previous) => {
    if (hover.value === undefined) return
    const time = previous.points[hover.value]?.time
    const matching = chart.points.findIndex((p) => p.time === time)
    hover.value = matching < 0 ? undefined : matching
  },
)

function inspect(event: PointerEvent) {
  const rect = (event.currentTarget as HTMLElement).getBoundingClientRect()
  hover.value = nearestPoint(props.chart.points, (400 * (event.clientX - rect.left)) / rect.width)
}

function move(event: KeyboardEvent) {
  const end = props.chart.points.length - 1
  const positions: Record<string, number> = {
    ArrowLeft: Math.max(index.value - 1, 0),
    ArrowRight: Math.min(index.value + 1, end),
    Home: 0,
    End: end,
  }
  if (!Object.hasOwn(positions, event.key)) return
  event.preventDefault()
  hover.value = positions[event.key]
}
</script>

<template>
  <div v-if="point && last" class="plot min-w-0 tabular-nums">
    <div class="flex flex-wrap items-baseline gap-x-3 gap-y-1">
      <strong class="text-2xl font-semibold tracking-tight text-ink"
        >{{ formatNumber(point.value)
        }}<span v-if="unit" class="ml-1 text-sm font-medium">{{ unit }}</span></strong
      >
      <span class="text-xs text-muted">{{ metricDate(point.time) }}</span>
      <span
        v-if="chart.delta !== null && !unit"
        class="delta ml-auto text-xs text-muted"
        :class="{ invisible: hover != null }"
        >较上次
        <b class="text-ink"
          >{{ chart.delta > 0 ? '+' : '' }}{{ formatNumber(chart.delta) }}</b
        ></span
      >
    </div>
    <div
      v-if="chart.points.length > 1"
      class="mt-2 grid min-w-0 grid-cols-[auto_minmax(0,1fr)] gap-x-2 text-xs text-muted"
    >
      <div
        class="flex flex-col py-1.5 text-right"
        :class="flat ? 'justify-center' : 'justify-between'"
      >
        <span>{{ formatNumber(chart.max) }}</span>
        <span v-if="!flat">{{ formatNumber(chart.min) }}</span>
      </div>
      <div
        class="trace relative cursor-crosshair rounded-md"
        role="slider"
        tabindex="0"
        :aria-label="label + '趋势，左右键查看数据点'"
        :aria-valuemin="1"
        :aria-valuemax="chart.points.length"
        :aria-valuenow="index + 1"
        :aria-valuetext="metricDate(point.time) + ' ' + formatNumber(point.value) + (unit ?? '')"
        @pointermove="inspect"
        @pointerdown="inspect"
        @pointerleave="hover = undefined"
        @keydown="move"
        @blur="hover = undefined"
      >
        <svg
          class="absolute inset-0 size-full"
          viewBox="0 0 400 124"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          <defs>
            <linearGradient :id="area" x1="0" x2="0" y1="0" y2="1">
              <stop stop-color="currentColor" stop-opacity="0.23" />
              <stop offset="1" stop-color="currentColor" stop-opacity="0.01" />
            </linearGradient>
          </defs>
          <path
            d="M8 11H392M8 36H392M8 61H392M8 86H392M8 111H392"
            stroke="var(--sw-border)"
            stroke-dasharray="4 4"
            vector-effect="non-scaling-stroke"
          />
          <polygon
            :points="first.x + ',119 ' + chart.path + last.x + ',119'"
            :fill="'url(#' + area + ')'"
          />
          <polyline
            :points="chart.path"
            fill="none"
            stroke="currentColor"
            stroke-width="2.25"
            stroke-linecap="round"
            stroke-linejoin="round"
            vector-effect="non-scaling-stroke"
          />
          <path
            v-if="hover != null"
            :d="'M' + point.x + ' 4V119'"
            stroke="currentColor"
            opacity="0.6"
            stroke-dasharray="3 3"
            vector-effect="non-scaling-stroke"
          />
        </svg>
        <span
          class="marker"
          :style="{ left: point.x / 4 + '%', top: (point.y / 124) * 100 + '%' }"
        />
      </div>
      <div class="col-start-2 flex justify-between px-[2%] pt-1">
        <span>{{ chart.startLabel }}</span>
        <span>{{ chart.endLabel }}</span>
      </div>
    </div>
    <p v-else-if="!hideHint" class="hint mt-3">已有一个数据点，再采集一次即可查看趋势。</p>
  </div>
</template>

<style scoped>
.plot {
  container-type: inline-size;
}
@container (max-width: 400px) {
  .delta {
    margin-left: 0;
  }
}
.trace {
  height: var(--plot-height, 130px);
  color: var(--plot-color, var(--sw-plot));
  touch-action: pan-y;
}
.marker {
  position: absolute;
  border-radius: 50%;
  width: 10px;
  height: 10px;
  transform: translate(-50%, -50%);
  border: 2px solid var(--sw-panel);
  background: currentColor;
  box-shadow: 0 0 0 3px color-mix(in srgb, currentColor 16%, transparent);
}
</style>
