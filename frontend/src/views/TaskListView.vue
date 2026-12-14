<script setup lang="ts">
import {
  CalendarClock,
  ChartSpline,
  ChevronLeft,
  ChevronRight,
  LayoutTemplate,
  Pencil,
  Play,
  Plus,
  ScrollText,
  Search,
  Trash2,
  ArrowDownUp,
} from '@lucide/vue'
import { computed, onUnmounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import AppSelect from '@/components/common/AppSelect.vue'
import AppSwitch from '@/components/common/AppSwitch.vue'
import { describeSchedule, scheduleTime } from '@/lib/schedule'
import EmptyState from '@/components/common/EmptyState.vue'
import LoadingSkeleton from '@/components/common/LoadingSkeleton.vue'
import ModulePageShell from '@/components/common/ModulePageShell.vue'
import OutcomeBadge from '@/components/common/OutcomeBadge.vue'
import { ApiError, api, withQuery } from '@/lib/client'
import { LIST_POLL_MS, PAGE_SIZE, taskEditorPath } from '@/lib/constants'
import { formatDateTime } from '@/lib/format'
import { moduleById } from '@/lib/navigation'
import { useCatalogStore } from '@/stores/catalog'
import { useUiStore } from '@/stores/ui'
import type { Page, Run, Task, TaskType } from '@/types/api'

const route = useRoute()
const router = useRouter()
const ui = useUiStore()
const catalog = useCatalogStore()
const tasks = ref<Task[]>([])
const total = ref(0)
const page = ref(1)
const keyword = ref('')
const loading = ref(true)
const error = ref('')
const busyId = ref('')
let timer = 0
let searchTimer = 0

const taskType = computed(() => route.meta.taskType as TaskType)
const current = computed(() => moduleById(route.meta.module))
const sortKey = ref('')
const ascending = ref(true)
const sorted = computed(() => {
  const key = sortKey.value
  if (!key) return tasks.value
  const value = (task: Task) =>
    key === 'schedule' ? task.schedule.expression : key === 'next' ? task.next_run_at : task.name
  return [...tasks.value].sort(
    (a, b) =>
      value(a).localeCompare(value(b), 'zh', { numeric: true }) * (ascending.value ? 1 : -1),
  )
})
let requestId = 0

async function load(): Promise<void> {
  const version = ++requestId
  error.value = ''
  try {
    const result = await api<Page<Task>>(
      withQuery('/tasks', {
        task_type: taskType.value,
        q: keyword.value.trim() || undefined,
        limit: PAGE_SIZE,
        offset: (page.value - 1) * PAGE_SIZE,
      }),
    )
    if (version !== requestId) return
    if (!result.items.length && page.value > 1 && result.total <= (page.value - 1) * PAGE_SIZE) {
      page.value = Math.max(1, Math.ceil(result.total / PAGE_SIZE))
      return load()
    }
    tasks.value = result.items
    total.value = result.total
    await catalog.refresh()
  } catch (caught) {
    if (version === requestId)
      error.value = caught instanceof ApiError ? caught.message : '任务列表加载失败'
  } finally {
    if (version === requestId) loading.value = false
  }
}

watch(
  () => route.name,
  () => {
    page.value = 1
    keyword.value = ''
    loading.value = true
    void load()
  },
  { immediate: true },
)

watch(keyword, () => {
  window.clearTimeout(searchTimer)
  searchTimer = window.setTimeout(() => {
    page.value = 1
    void load()
  }, 300)
})

timer = window.setInterval(() => void load(), LIST_POLL_MS)
onUnmounted(() => {
  window.clearInterval(timer)
  window.clearTimeout(searchTimer)
})

async function toggle(task: Task) {
  busyId.value = task.id
  try {
    await api<Task>(`/tasks/${task.id}`, {
      method: 'PATCH',
      body: JSON.stringify({ enabled: !task.enabled }),
    })
    await load()
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught.message : '无法切换启用状态'
  } finally {
    busyId.value = ''
  }
}

async function run(task: Task) {
  if (task.task_type === 'load_test') {
    const accepted = await ui.confirm({
      title: '开始压力测试',
      message: `「${task.name}」会立即向目标发送多批请求。确认开始？`,
      confirmLabel: '开始压测',
      tone: 'primary',
    })
    if (!accepted) return
  }
  busyId.value = task.id
  try {
    const result = await api<Run>(`/tasks/${task.id}/run`, { method: 'POST' })
    if (!result.log_retained) {
      ui.flash(result.summary + ' · 正常运行，按设置未保存日志')
      await load()
      return
    }
    ui.flash('运行已完成')
    await router.push(`/runs/${result.id}`)
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught.message : '运行失败'
  } finally {
    busyId.value = ''
  }
}

function goToPage(next: number) {
  page.value = next
  void load()
}

async function remove(task: Task) {
  const accepted = await ui.confirm({
    title: '删除任务',
    message: `删除「${task.name}」后，历史运行记录仍会保留。确认删除？`,
    confirmLabel: '删除',
    tone: 'danger',
  })
  if (!accepted) return
  busyId.value = task.id
  try {
    await api<void>(`/tasks/${task.id}`, { method: 'DELETE' })
    ui.flash('任务已删除')
    await load()
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught.message : '删除失败'
  } finally {
    busyId.value = ''
  }
}
</script>

<template>
  <ModulePageShell
    :title="current.name"
    :description="route.meta.description"
    :icon="current.icon"
    :accent="current.accent"
  >
    <template #actions>
      <RouterLink v-if="taskType === 'page_change'" class="btn-ghost" to="/pages/templates"
        ><LayoutTemplate :size="15" />监控模板</RouterLink
      >
      <RouterLink class="btn-primary" :to="taskEditorPath(taskType)">
        <Plus :size="16" />
        新建
      </RouterLink>
    </template>
    <div class="list-filters">
      <label class="finder"
        ><Search :size="16" /><input
          v-model="keyword"
          type="search"
          placeholder="搜索任务名称或地址"
          aria-label="搜索当前列表"
      /></label>
      <span class="hint">共 {{ total }} 项</span>
      <div class="sort">
        <AppSelect
          v-model="sortKey"
          aria-label="当前页排序"
          :options="[
            { value: '', label: '默认排序' },
            { value: 'name', label: '任务名称' },
            { value: 'schedule', label: '运行计划' },
            { value: 'next', label: '下次运行' },
          ]"
        />
        <button
          v-if="sortKey"
          class="icon-btn"
          type="button"
          :title="ascending ? '当前升序，点击降序' : '当前降序，点击升序'"
          @click="ascending = !ascending"
        >
          <ArrowDownUp :size="15" />
        </button>
      </div>
    </div>
    <p v-if="error" class="banner banner-danger" role="alert">{{ error }}</p>
    <LoadingSkeleton v-if="loading" />
    <EmptyState
      v-else-if="total === 0"
      :title="keyword.trim() ? '没有匹配的任务' : '这里还是空的'"
      :description="
        keyword.trim()
          ? '换一个关键字，或清空搜索。'
          : '创建第一个任务后，调度器会按计划调用抓取器。'
      "
      :icon="current.icon"
      :accent="current.accent"
    >
      <RouterLink v-if="!keyword.trim()" class="btn-primary" :to="taskEditorPath(taskType)"
        >新建任务</RouterLink
      >
    </EmptyState>
    <div v-else class="task-list">
      <article v-for="task in sorted" :key="task.id" class="task-card card">
        <div class="task-main">
          <div class="identity">
            <div class="title-line">
              <RouterLink
                class="task-name"
                :title="task.name"
                :to="taskEditorPath(taskType, task.id)"
                >{{ task.name }}</RouterLink
              >
              <span v-if="task.running" class="badge" data-tone="cyan">运行中</span>
              <OutcomeBadge v-else :outcome="task.last_outcome" />
            </div>
            <div class="address">
              <span>{{ task.request.method }}</span
              ><code :title="task.request.url.split('?')[0]">{{
                task.request.url.split('?')[0]
              }}</code>
            </div>
            <p v-if="task.description" class="hint note">{{ task.description }}</p>
          </div>
          <div class="timing">
            <div class="frequency" :title="task.schedule.expression">
              <CalendarClock :size="16" />{{ describeSchedule(task.schedule.expression) }}
              <small v-if="task.schedule.kind === 'cron'">{{
                task.schedule.timezone === 'UTC+08:00' ? '北京时间' : 'UTC'
              }}</small>
            </div>
            <p v-if="task.enabled" class="hint">
              下次
              {{
                scheduleTime(
                  task.next_run_at,
                  task.schedule.timezone,
                  task.schedule.kind === 'interval',
                )
              }}{{
                task.schedule.kind === 'interval'
                  ? task.schedule.timezone === 'UTC+08:00'
                    ? ' 北京时间'
                    : ' UTC'
                  : ''
              }}
            </p>
            <p v-else class="hint">已暂停自动运行</p>
          </div>
          <div class="toggle">
            <span>{{ task.enabled ? '已启用' : '已暂停' }}</span>
            <AppSwitch
              :aria-label="'自动运行 ' + task.name"
              :model-value="task.enabled"
              :disabled="!!busyId"
              @update:model-value="toggle(task)"
            />
          </div>
        </div>
        <footer>
          <div class="meta">
            <span>{{ task.requester.name }}</span
            ><span>{{ task.proxy.provider === 'direct' ? '直连' : task.proxy.provider }}</span>
            <span v-for="tag in task.tags" :key="tag">{{ tag }}</span>
            <span v-if="task.last_run_at">上次 {{ formatDateTime(task.last_run_at) }}</span>
          </div>
          <div class="actions">
            <RouterLink
              v-if="task.extract_rules.some((r) => r.value_type === 'integer')"
              :to="taskEditorPath(taskType, task.id)"
              ><ChartSpline :size="15" />趋势</RouterLink
            >
            <RouterLink :to="{ path: '/runs', query: { task_id: task.id } }"
              ><ScrollText :size="15" />日志</RouterLink
            >
            <RouterLink :to="taskEditorPath(taskType, task.id)"
              ><Pencil :size="14" />编辑</RouterLink
            >
            <button
              type="button"
              class="manual"
              :disabled="!!busyId || task.running"
              @click="run(task)"
            >
              <Play :size="14" />运行
            </button>
            <button
              type="button"
              class="delete"
              title="删除任务"
              :aria-label="'删除 ' + task.name"
              :disabled="!!busyId"
              @click="remove(task)"
            >
              <Trash2 :size="15" />
            </button>
          </div>
        </footer>
      </article>
      <div v-if="total > PAGE_SIZE" class="pager">
        <button class="btn-ghost" type="button" :disabled="page <= 1" @click="goToPage(page - 1)">
          <ChevronLeft :size="16" />上一页
        </button>
        <span>{{ page }} / {{ Math.ceil(total / PAGE_SIZE) }}</span>
        <button
          class="btn-ghost"
          type="button"
          :disabled="page * PAGE_SIZE >= total"
          @click="goToPage(page + 1)"
        >
          下一页<ChevronRight :size="16" />
        </button>
      </div>
    </div>
  </ModulePageShell>
</template>
<style scoped>
.list-filters,
.finder,
.sort,
.title-line,
.address,
.frequency,
.toggle,
footer,
.meta,
.actions,
.actions > * {
  display: flex;
  align-items: center;
  gap: 10px;
}
.list-filters {
  flex-wrap: wrap;
  margin: 5px 0 0;
}
.finder {
  flex: 1 1 180px;
  max-width: 360px;
  background: var(--sw-panel);
  border-radius: 10px;
  border: 1px solid var(--sw-border-strong);
  padding: 0 12px;
  color: var(--sw-muted);
  height: 37px;
}
.finder input {
  outline: none;
  min-width: 0;
  width: 100%;
  color: var(--sw-ink);
}
.finder:focus-within {
  border-color: var(--sw-cyan);
}
.sort {
  margin-left: auto;
  gap: 4px;
}
.sort :deep(.sw-select) {
  width: 118px;
}
.task-list {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 13px;
  container-type: inline-size;
}
.task-card {
  overflow: hidden;
  border-radius: 14px;
}
.task-card:hover {
  border-color: var(--sw-border-strong);
}
.task-main {
  display: grid;
  grid-template-columns: minmax(0, 1.4fr) minmax(260px, 1fr) auto;
  align-items: center;
  gap: 20px;
  padding: 19px 21px;
}
.identity,
.timing {
  min-width: 0;
}
.task-name {
  font-size: 16px;
  font-weight: 650;
  color: var(--sw-ink);
  overflow-wrap: anywhere;
}
.task-name:hover {
  color: var(--sw-accent-text);
}
.title-line {
  flex-wrap: wrap;
  gap: 6px 10px;
}
.title-line .badge {
  white-space: nowrap;
  flex: none;
}
.address {
  font-size: 12px;
  color: var(--sw-muted);
  gap: 7px;
  margin-top: 7px;
}
.address span {
  font-size: 11px;
  font-weight: 700;
  color: var(--sw-accent-text);
  background: color-mix(in srgb, var(--sw-cyan) 9%, transparent);
  border-radius: 5px;
  padding: 2px 5px;
}
.address code {
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.note {
  margin-top: 7px;
  overflow-wrap: anywhere;
}
.frequency {
  gap: 7px;
  flex-wrap: wrap;
  font-weight: 550;
  overflow-wrap: anywhere;
}
.frequency svg {
  color: var(--sw-accent-text);
}
.frequency small {
  color: var(--sw-muted);
  font-weight: 400;
}
.timing p {
  margin-top: 7px;
  font-variant-numeric: tabular-nums;
}
.toggle {
  font-size: 13px;
  white-space: nowrap;
  color: var(--sw-muted);
}
footer {
  padding: 9px 14px 9px 21px;
  flex-wrap: wrap;
  justify-content: space-between;
  border-top: 1px solid var(--sw-border);
  background: color-mix(in srgb, var(--sw-panel-elevated) 75%, transparent);
}
.meta {
  font-size: 12px;
  color: var(--sw-muted);
  flex-wrap: wrap;
  gap: 6px 10px;
}
.meta span + span {
  border-left: 1px solid var(--sw-border-strong);
  padding-left: 10px;
}
.actions {
  gap: 4px;
  flex-wrap: wrap;
}
.actions > * {
  min-height: 32px;
  padding: 0 10px;
  gap: 5px;
  border-radius: 7px;
  white-space: nowrap;
  color: var(--sw-muted);
  font-size: 13px;
}
.actions > *:hover,
.actions .manual {
  background: color-mix(in srgb, var(--sw-cyan) 10%, transparent);
  color: var(--sw-accent-text);
}
.actions .manual:hover {
  background: color-mix(in srgb, var(--sw-cyan) 18%, transparent);
}
.actions .delete:hover {
  background: #f43f5e10;
  color: var(--sw-rose);
}
button:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}
@container (max-width:720px) {
  .task-main {
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 14px;
    padding: 16px;
  }
  .toggle {
    grid-row: 1;
    grid-column: 2;
    align-self: start;
  }
  .timing {
    grid-column: 1/-1;
    display: flex;
    flex-wrap: wrap;
    gap: 6px 15px;
    align-items: center;
  }
  .timing p {
    margin: 0;
  }
  footer {
    padding: 11px 14px;
  }
  .actions > * {
    padding: 0 7px;
  }
}
@container (max-width:440px) {
  .toggle > span {
    display: none;
  }
  .actions {
    width: 100%;
    justify-content: space-between;
    gap: 0;
  }
  .actions > * {
    padding: 0 4px;
  }
  .meta {
    gap: 6px;
  }
  .meta span + span {
    padding-left: 6px;
  }
}
@media (max-width: 560px) {
  .finder {
    flex-basis: 100%;
    max-width: none;
  }
}
</style>
