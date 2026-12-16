<script setup lang="ts">
import { computed, useId } from 'vue'
import { VBtn } from 'vuetify/components/VBtn'
import { previewMetrics, resultGroup, summarizeHistory } from '@/lib/activity'
import { metricSeries } from '@/lib/metricSeries'
import type { Task, TaskActivityData } from '@/types/api'

const props = defineProps<{ task: Task; data: TaskActivityData }>()
defineEmits<{ expand: [metric?: string] }>()
const uid = useId()
const history = computed(() => summarizeHistory(props.data.runs))
const charts = computed(() =>
  previewMetrics(props.task).map((name) => ({
    name,
    label: name || '响应耗时',
    series: name
      ? metricSeries(props.data.samples, name)
      : metricSeries(history.value.latency, 'ms'),
  })),
)
const runHint = computed(() => {
  const { normal, changed, problem } = history.value.counts
  return '从左到右由旧到新，正常 ' + normal + '，变化 ' + changed + '，异常 ' + problem
})
</script>

<template>
  <div v-if="data.runs.length || data.samples.length" class="preview">
    <VBtn
      variant="text"
      class="strip"
      :title="runHint"
      :aria-label="'展开运行记录，' + runHint"
      @click="$emit('expand')"
    >
      <span>运行记录</span>
      <span v-if="history.runs.length" class="beats" aria-hidden="true">
        <i v-for="run in history.runs" :key="run.id" :data-result="resultGroup(run.outcome)" />
      </span>
      <span v-else class="empty">暂无记录</span>
    </VBtn>
    <VBtn
      v-for="({ name, label, series }, i) in charts"
      :key="label"
      variant="text"
      class="strip trend"
      :title="label + ' · 展开运行动态'"
      :aria-label="'展开' + label + '趋势'"
      @click="$emit('expand', name)"
    >
      <span class="truncate">{{ label }}</span>
      <span v-if="series.points.length" class="spark" aria-hidden="true">
        <svg v-if="series.points.length > 1" viewBox="0 0 400 124" preserveAspectRatio="none">
          <defs>
            <linearGradient :id="uid + '-' + i" x1="0" x2="0" y1="0" y2="1">
              <stop stop-color="currentColor" stop-opacity=".18" />
              <stop offset="1" stop-color="currentColor" stop-opacity=".01" />
            </linearGradient>
          </defs>
          <polygon
            :points="'8,124 ' + series.path + '392,124'"
            :fill="'url(#' + uid + '-' + i + ')'"
          />
          <polyline
            :points="series.path"
            stroke="currentColor"
            stroke-width="1.8"
            stroke-linecap="round"
            stroke-linejoin="round"
            vector-effect="non-scaling-stroke"
            fill="none"
          />
        </svg>
        <i
          class="dot"
          :style="{
            left: series.points.at(-1)!.x / 4 + '%',
            top: (series.points.at(-1)!.y / 124) * 100 + '%',
          }"
        />
      </span>
      <span v-else class="empty">暂无样本</span>
    </VBtn>
  </div>
</template>

<style scoped>
.preview {
  display: flex;
  gap: 20px;
  padding: 0 14px 9px;
  align-items: center;
}
.strip.v-btn {
  flex: 1;
  min-width: 0;
  padding: 0 6px;
  height: 34px;
  font-size: 12px;
  color: var(--sw-muted);
  font-weight: 500;
}
.strip :deep(.v-btn__content) {
  width: 100%;
  min-width: 0;
  justify-content: flex-start;
  gap: 10px;
}
.strip :deep(.v-btn__content) > span:first-child {
  max-width: 42%;
}
.spark,
.beats {
  display: flex;
  align-items: center;
  min-width: 0;
  flex: 1;
  height: 24px;
  position: relative;
}
.beats {
  gap: clamp(1px, 0.28cqw, 3px);
}
.beats i {
  flex: 1;
  max-width: 9px;
  height: 16px;
  border-radius: 3px;
  background: var(--sw-good);
}
.beats [data-result='changed'] {
  background: var(--sw-change);
}
.beats [data-result='problem'] {
  background: var(--sw-bad);
}
.beats::after {
  content: '';
  flex: auto;
  border-bottom: 2px dotted var(--sw-border);
}
.spark {
  color: var(--sw-plot);
}
.trend + .trend .spark {
  color: var(--sw-indigo);
}
.spark svg {
  height: 100%;
  width: 100%;
}
.dot {
  position: absolute;
  transform: translate(-50%, -50%);
  background: currentColor;
  width: 5px;
  height: 5px;
  border-radius: 50%;
}
.empty {
  font-weight: 400;
  color: var(--sw-faint);
}
@container (max-width:650px) {
  .preview {
    gap: 0 10px;
    flex-wrap: wrap;
    padding: 0 10px 8px;
  }
  .preview .strip:first-child {
    flex: 1 0 100%;
  }
  .strip :deep(.v-btn__content) {
    gap: 6px;
  }
  .spark {
    height: 19px;
  }
  .beats i {
    height: 13px;
  }
}
</style>
