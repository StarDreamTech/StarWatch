<script setup lang="ts">
import { ArrowLeft, CalendarClock, Clock3, Pencil, Play, ScrollText } from '@lucide/vue'
import { computed, ref, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { VBtn } from 'vuetify/components/VBtn'
import LoadingSkeleton from '@/components/common/LoadingSkeleton.vue'
import MetricCharts from '@/components/common/MetricCharts.vue'
import TaskVisibility from '@/components/common/TaskVisibility.vue'
import TaskRename from '@/components/common/TaskRename.vue'
import TaskActivity from '@/components/common/TaskActivity.vue'
import TaskStatus from '@/components/common/TaskStatus.vue'
import { metricNames, resultGroup } from '@/lib/activity'
import { api, ApiError } from '@/lib/client'
import { LIST_POLL_MS, taskEditorPath, taskListPath } from '@/lib/constants'
import { describeSchedule } from '@/lib/schedule'
import { displayLabel, displayZone, ianaZone, scheduleTime, zoneLabel } from '@/lib/timezone'
import { useCatalogStore } from '@/stores/catalog'
import { useUiStore } from '@/stores/ui'
import type { Run, Task, TaskType } from '@/types/api'

const route = useRoute()
const router = useRouter()
const catalog = useCatalogStore()
const ui = useUiStore()
const task = shallowRef<Task>()
const names = computed(() => (task.value ? metricNames(task.value) : []))
const error = ref('')
const running = ref(false)
const retry = ref(0)
const list = computed(() => taskListPath(route.meta.taskType as TaskType))

function back() {
  const previous = router.options.history.state.back
  if (
    previous === '/' ||
    previous === list.value ||
    (typeof previous === 'string' && previous.startsWith('/runs'))
  ) {
    router.back()
  } else {
    void router.push(list.value)
  }
}

watch(
  [() => route.path, retry],
  (_, __, cleanup) => {
    const id = String(route.params.id)
    const type = route.meta.taskType
    const controller = new AbortController()
    const { signal } = controller
    task.value = undefined
    running.value = false
    error.value = ''
    let timer: number
    async function refresh() {
      const before = task.value
      try {
        if (before && (document.hidden || running.value)) return
        const next = await api<Task>('/tasks/' + encodeURIComponent(id), { signal })
        if (signal.aborted || running.value || task.value !== before) return
        if (next.task_type !== type) {
          error.value = '该任务属于其他模块。'
          return
        }
        if (before?.running && !next.running) void catalog.refresh()
        task.value = next
        error.value = ''
      } catch (e) {
        if (signal.aborted || running.value || task.value !== before) return
        if (e instanceof ApiError && [401, 403, 404].includes(e.status)) task.value = undefined
        error.value = e instanceof ApiError ? e.message : '任务读取失败'
      } finally {
        if (!signal.aborted && task.value) {
          timer = window.setTimeout(
            refresh,
            task.value.running && !error.value ? 1200 : LIST_POLL_MS,
          )
        }
      }
    }
    void refresh()
    cleanup(() => {
      controller.abort()
      window.clearTimeout(timer)
    })
  },
  { immediate: true },
)

// Manual collection uses the saved task and stays on the chart.
async function collect() {
  const current = task.value
  if (!current || current.running || running.value || current.task_type === 'load_test') return
  running.value = true
  error.value = ''
  try {
    const result = await api<Run>('/tasks/' + current.id + '/run', { method: 'POST' })
    void catalog.refresh()
    if (task.value?.id !== current.id) return
    task.value = { ...task.value, last_run_at: result.started_at, last_outcome: result.outcome }
    if (resultGroup(result.outcome) === 'problem') error.value = result.summary
    else ui.flash('采集完成')
  } catch (e) {
    if (task.value?.id === current.id) error.value = e instanceof ApiError ? e.message : '采集失败'
  } finally {
    if (task.value?.id === current.id) running.value = false
  }
}

function visibilityChanged(saved: Task) {
  if (task.value?.id === saved.id) task.value = { ...task.value, is_public: saved.is_public }
}

function renamed(saved: Task) {
  if (task.value?.id === saved.id) task.value = { ...task.value, name: saved.name }
}
</script>

<template>
  <section class="page detail-page">
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex min-w-0 flex-1 basis-80 items-center gap-3">
        <VBtn icon size="small" aria-label="返回" title="返回" @click="back"
          ><ArrowLeft :size="17"
        /></VBtn>
        <div class="min-w-0">
          <div class="flex flex-wrap items-center gap-x-3 gap-y-1">
            <div class="flex min-w-0 items-center gap-1">
              <h1 class="text-xl font-semibold wrap-anywhere">{{ task?.name ?? '任务详情' }}</h1>
              <TaskRename v-if="task" :key="task.id" :task="task" @saved="renamed" />
            </div>
            <TaskStatus v-if="task" :task="task" />
            <TaskVisibility
              v-if="task"
              :key="'share' + task.id"
              :task="task"
              @saved="visibilityChanged"
            />
          </div>
          <div
            v-if="task"
            class="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted"
          >
            <span class="inline-flex items-center gap-1.5"
              ><CalendarClock :size="14" class="shrink-0" />{{
                describeSchedule(task.schedule.expression)
              }}
              <template
                v-if="
                  task.schedule.kind === 'cron' && ianaZone(task.schedule.timezone) !== displayZone
                "
                >{{ zoneLabel(task.schedule.timezone) }}</template
              >
            </span>
            <span v-if="task.enabled" class="inline-flex items-center gap-1.5">
              <Clock3 :size="14" class="shrink-0" />下次运行
              {{ scheduleTime(task.next_run_at, task.schedule.kind === 'interval') }} ·
              {{ displayLabel }}
            </span>
          </div>
        </div>
      </div>
      <div v-if="task" class="controls flex flex-wrap items-center gap-2">
        <VBtn :to="{ path: '/runs', query: { task_id: task.id } }"
          ><ScrollText :size="15" />运行日志</VBtn
        >
        <VBtn :to="taskEditorPath(task.task_type, task.id)"><Pencil :size="14" />编辑配置</VBtn>
        <VBtn
          v-if="task.task_type !== 'load_test'"
          color="primary"
          variant="flat"
          :loading="running"
          :disabled="task.running"
          @click="collect"
        >
          <Play :size="14" />{{ task.task_type === 'page_change' ? '立即采集' : '立即运行' }}
        </VBtn>
      </div>
    </header>
    <p
      v-if="error"
      class="banner banner-danger flex items-center justify-between gap-2"
      role="alert"
    >
      {{ error }}
      <VBtn v-if="!task" size="small" @click="retry++">重新加载</VBtn>
    </p>
    <template v-if="task">
      <MetricCharts v-if="names.length" :key="task.id" :task="task" :names="names" />
      <div v-else class="card min-w-0 p-4 md:p-6">
        <TaskActivity :task="task" />
      </div>
    </template>
    <LoadingSkeleton v-else-if="!error" />
  </section>
</template>

<style scoped>
.detail-page {
  container-type: inline-size;
  gap: 20px;
  padding-top: 4px;
}
@container (max-width: 680px) {
  .controls {
    width: 100%;
  }
  .controls .v-btn {
    flex: 1;
    min-width: 0;
    padding-inline: 7px;
  }
}
</style>
