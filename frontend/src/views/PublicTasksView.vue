<script setup lang="ts">
import DataTablePager from '@/components/common/data-table/DataTablePager.vue'
import { onMounted, onUnmounted, ref, shallowRef } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowLeft, ChevronRight, Globe2 } from '@lucide/vue'
import { VBtn } from 'vuetify/components/VBtn'
import { VTable } from 'vuetify/components/VTable'
import MetricCharts from '@/components/common/MetricCharts.vue'
import TaskStatus from '@/components/common/TaskStatus.vue'
import LoadingSkeleton from '@/components/common/LoadingSkeleton.vue'
import OutcomeBadge from '@/components/common/OutcomeBadge.vue'
import { api, ApiError, withQuery } from '@/lib/client'
import { formatDateTime, formatLatency } from '@/lib/format'
import { displayLabel } from '@/lib/timezone'
import { PAGE_SIZE, TASK_TYPE_LABEL } from '@/lib/constants'
import type { Page, PublicTask, PublicDetail } from '@/types/api'

const id = String(useRoute().params.id || '')
const task = shallowRef<PublicDetail>()
const page = ref(1)
const pageSize = ref(PAGE_SIZE)
const directory = shallowRef<Page<PublicTask>>()
const loading = ref(true)
const error = ref('')
let controller: AbortController | undefined
let timer = 0
function goToPage(next: number, size: number) {
  pageSize.value = size
  loading.value = true
  void load(next)
}
async function load(target = page.value) {
  controller?.abort()
  controller = new AbortController()
  const { signal } = controller
  try {
    if (id) {
      const detail = await api<PublicDetail>('/public/tasks/' + encodeURIComponent(id), { signal })
      if (signal.aborted) return
      task.value = detail
    } else {
      const list = await api<Page<PublicTask>>(
        withQuery('/public/tasks', {
          limit: pageSize.value,
          offset: (target - 1) * pageSize.value,
        }),
        { signal },
      )
      if (signal.aborted) return
      if (!list.items.length && target > 1) {
        void load(1)
        return
      }
      directory.value = list
      page.value = target
    }
    error.value = ''
  } catch (e) {
    if (signal.aborted) return
    task.value = undefined
    directory.value = undefined
    error.value = e instanceof ApiError ? e.message : '加载失败，请稍后重试'
  } finally {
    if (!signal.aborted) loading.value = false
  }
}
onMounted(() => {
  void load()
  timer = window.setInterval(() => {
    if (!document.hidden) void load()
  }, 30000)
})
onUnmounted(() => {
  controller?.abort()
  window.clearInterval(timer)
})
</script>
<template>
  <main class="mx-auto grid w-full max-w-5xl min-w-0 gap-5 px-4 py-6 sm:px-6">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <VBtn variant="text" :to="id ? '/public' : '/'"
        ><ArrowLeft :size="15" />{{ id ? '公开监控' : '星哨首页' }}</VBtn
      >
      <div class="flex items-center gap-1.5 text-xs text-muted">
        <Globe2 :size="14" />公开只读 · {{ displayLabel }}
      </div>
    </div>
    <LoadingSkeleton v-if="loading" />
    <div
      v-else-if="error"
      class="card flex flex-wrap items-center justify-between gap-3 p-5"
      role="alert"
    >
      {{ error }}<VBtn @click="load()">重新加载</VBtn>
    </div>
    <template v-else-if="task">
      <header class="flex flex-wrap items-center gap-3">
        <h1 class="min-w-0 text-xl font-semibold wrap-anywhere">{{ task.name }}</h1>
        <TaskStatus :task="task" />
      </header>
      <MetricCharts v-if="task.metrics.length" :task="task" :names="task.metrics" readonly />
      <section class="card min-w-0 p-4 sm:p-5">
        <h2 class="mb-3 text-base font-semibold">最近运行</h2>
        <VTable v-if="task.runs.length" density="compact">
          <thead>
            <tr>
              <th>运行时间</th>
              <th>结果</th>
              <th>响应码</th>
              <th>耗时</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(r, i) in task.runs" :key="i">
              <td>{{ formatDateTime(r.started_at) }}</td>
              <td><OutcomeBadge :outcome="r.outcome" /></td>
              <td>{{ r.status_code ?? '—' }}</td>
              <td>{{ formatLatency(r.latency_ms) }}</td>
            </tr>
          </tbody>
        </VTable>
        <p v-else class="hint">暂无运行记录</p>
      </section>
    </template>
    <template v-else-if="directory">
      <h1 class="text-xl font-semibold">公开监控</h1>
      <p v-if="!directory.items.length" class="card p-8 text-center text-muted">还没有公开的任务</p>
      <RouterLink
        v-for="row in directory.items"
        :key="row.id"
        :to="'/public/' + row.id"
        class="card flex min-w-0 items-center gap-3 p-4 hover:border-[var(--sw-plot)]"
      >
        <div class="min-w-0 flex-1">
          <h2 class="font-semibold wrap-anywhere">{{ row.name }}</h2>
          <p class="mt-1 text-xs text-muted">
            {{ TASK_TYPE_LABEL[row.task_type] }} ·
            {{ row.last_run_at ? '上次运行 ' + formatDateTime(row.last_run_at) : '待运行' }}
          </p>
        </div>
        <TaskStatus :task="row" /><ChevronRight :size="16" class="shrink-0 text-muted" />
      </RouterLink>
      <DataTablePager
        :total="directory.total"
        :page="page"
        :page-size="pageSize"
        :loading="loading"
        @change="goToPage"
      />
    </template>
  </main>
</template>
<style scoped>
th,
td {
  white-space: nowrap;
}
</style>
