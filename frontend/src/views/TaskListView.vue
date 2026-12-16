<script setup lang="ts">
import { VBtn } from 'vuetify/components/VBtn'
import { VTextField } from 'vuetify/components/VTextField'
import {
  CalendarClock,
  Activity,
  ChartSpline,
  ChevronDown,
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
import { VSwitch } from 'vuetify/components/VSwitch'
import { describeSchedule } from '@/lib/schedule'
import EmptyState from '@/components/common/EmptyState.vue'
import LoadingSkeleton from '@/components/common/LoadingSkeleton.vue'
import ModulePageShell from '@/components/common/ModulePageShell.vue'
import OutcomeBadge from '@/components/common/OutcomeBadge.vue'
import TaskRename from '@/components/common/TaskRename.vue'
import TaskPreview from '@/components/common/TaskPreview.vue'
import TaskVisibility from '@/components/common/TaskVisibility.vue'
import TaskActivity from '@/components/common/TaskActivity.vue'
import { endpoint, metricNames } from '@/lib/activity'
import { ApiError, api, withQuery } from '@/lib/client'
import { LIST_POLL_MS, PAGE_SIZE, taskDetailPath, taskEditorPath } from '@/lib/constants'
import { displayLabel, displayZone, ianaZone, zoneLabel, scheduleTime } from '@/lib/timezone'
import { formatDateTime } from '@/lib/format'
import { moduleById } from '@/lib/navigation'
import { useCatalogStore } from '@/stores/catalog'
import { useUiStore } from '@/stores/ui'
import type { Page, Run, Task, TaskType, TaskActivityData } from '@/types/api'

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
const expanded = ref(new Map<string, string | undefined>())
const activity = ref<Record<string, TaskActivityData>>({})
function toggleActivity(id: string, metric?: string) {
  if (expanded.value.has(id)) expanded.value.delete(id)
  else expanded.value.set(id, metric)
}
function setVisibility(saved: Task) {
  const row = tasks.value.find((t) => t.id === saved.id)
  if (row) row.is_public = saved.is_public
  void load()
}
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
    const result = await api<Page<Task> & { activity?: Record<string, TaskActivityData> }>(
      withQuery('/tasks', {
        task_type: taskType.value,
        include_activity: true,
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
    activity.value = result.activity ?? {}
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
    expanded.value.clear()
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

timer = window.setInterval(() => {
  if (!document.hidden) void load()
}, LIST_POLL_MS)
onUnmounted(() => {
  window.clearInterval(timer)
  window.clearTimeout(searchTimer)
})

function renamed(saved: Task) {
  const row = tasks.value.find((item) => item.id === saved.id)
  if (row) row.name = saved.name
  void load()
}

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
      <VBtn v-if="taskType === 'page_change'" to="/pages/templates"
        ><LayoutTemplate :size="15" />监控模板</VBtn
      >
      <VBtn color="primary" variant="flat" :to="taskEditorPath(taskType)">
        <Plus :size="16" />
        新建
      </VBtn>
    </template>
    <div class="list-filters">
      <VTextField
        v-model="keyword"
        :prepend-inner-icon="Search"
        class="finder"
        type="search"
        placeholder="搜索任务名称或地址"
        aria-label="搜索当前列表"
      />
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
        <VBtn
          v-if="sortKey"
          icon
          variant="text"
          size="small"
          type="button"
          :title="ascending ? '当前升序，点击降序' : '当前降序，点击升序'"
          @click="ascending = !ascending"
        >
          <ArrowDownUp :size="15" />
        </VBtn>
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
      <VBtn v-if="!keyword.trim()" color="primary" variant="flat" :to="taskEditorPath(taskType)"
        >新建任务</VBtn
      >
    </EmptyState>
    <div v-else class="task-list">
      <article
        v-for="task in sorted"
        :key="task.id"
        class="task-card card"
        :class="{ expanded: expanded.has(task.id) }"
      >
        <div class="task-main">
          <div class="identity">
            <div class="title-line">
              <div class="flex min-w-0 items-center gap-1">
                <RouterLink
                  class="task-name"
                  :title="task.name"
                  :to="taskDetailPath(taskType, task.id)"
                  >{{ task.name }}</RouterLink
                >
                <TaskRename :task="task" @saved="renamed" />
              </div>
              <span v-if="task.running" class="badge" data-tone="cyan">运行中</span>
              <OutcomeBadge v-else :outcome="task.last_outcome" />
            </div>
            <div class="address">
              <span>{{ task.request.method }}</span
              ><code :title="endpoint(task.request.url)">{{ endpoint(task.request.url) }}</code>
            </div>
            <p v-if="task.description" class="hint note">{{ task.description }}</p>
          </div>
          <div class="timing">
            <div class="frequency" :title="task.schedule.expression">
              <CalendarClock :size="16" />{{ describeSchedule(task.schedule.expression) }}
              <small v-if="task.schedule.kind === 'cron'">{{
                zoneLabel(task.schedule.timezone)
              }}</small>
            </div>
            <p v-if="task.enabled" class="hint">
              <time :datetime="task.next_run_at"
                >下次运行
                {{ scheduleTime(task.next_run_at, task.schedule.kind === 'interval') }}</time
              >
              <span
                v-if="
                  task.schedule.kind === 'interval' ||
                  ianaZone(task.schedule.timezone) !== displayZone
                "
                >{{ displayLabel }}</span
              >
            </p>
            <p v-else class="hint">已暂停自动运行</p>
          </div>
          <div class="toggle">
            <span>{{ task.enabled ? '已启用' : '已暂停' }}</span>
            <VSwitch
              :aria-label="'自动运行 ' + task.name"
              :model-value="task.enabled"
              :disabled="!!busyId"
              @update:model-value="toggle(task)"
            />
          </div>
        </div>
        <TaskPreview
          v-if="!expanded.has(task.id) && activity[task.id]"
          :task="task"
          :data="activity[task.id]"
          @expand="toggleActivity(task.id, $event)"
        />
        <footer>
          <div class="meta">
            <span>{{ task.requester.name }}</span
            ><span>{{ task.proxy.provider === 'direct' ? '直连' : task.proxy.provider }}</span>
            <span v-for="tag in task.tags" :key="tag">{{ tag }}</span>
            <span v-if="task.last_run_at">上次 {{ formatDateTime(task.last_run_at) }}</span>
          </div>
          <div class="actions">
            <TaskVisibility :task="task" @saved="setVisibility" />
            <VBtn
              v-if="metricNames(task).length"
              variant="text"
              size="small"
              color="primary"
              :to="taskDetailPath(taskType, task.id)"
              ><ChartSpline :size="15" />趋势</VBtn
            >
            <VBtn
              :variant="expanded.has(task.id) ? 'tonal' : 'text'"
              size="small"
              class="expand"
              aria-label="运行动态"
              title="运行动态"
              :aria-expanded="expanded.has(task.id)"
              @click="toggleActivity(task.id)"
              ><Activity :size="15" /><span><span class="prefix">运行</span>动态</span
              ><ChevronDown :size="13" class="arrow"
            /></VBtn>
            <VBtn variant="text" size="small" :to="{ path: '/runs', query: { task_id: task.id } }"
              ><ScrollText :size="15" />日志</VBtn
            >
            <VBtn variant="text" size="small" :to="taskEditorPath(taskType, task.id)"
              ><Pencil :size="14" />编辑</VBtn
            >
            <VBtn
              size="small"
              type="button"
              color="primary"
              variant="tonal"
              :disabled="!!busyId || task.running"
              @click="run(task)"
            >
              <Play :size="14" />运行
            </VBtn>
            <VBtn
              size="small"
              type="button"
              icon
              variant="text"
              color="error"
              title="删除任务"
              :aria-label="'删除 ' + task.name"
              :disabled="!!busyId"
              @click="remove(task)"
            >
              <Trash2 :size="15" />
            </VBtn>
          </div>
        </footer>
        <div v-if="expanded.has(task.id)" class="border-t border-line px-4 py-4 md:px-5">
          <TaskActivity
            :initial-metric="expanded.get(task.id)"
            :task="task"
            :data="activity[task.id]"
          />
        </div>
      </article>
      <div v-if="total > PAGE_SIZE" class="pager">
        <VBtn type="button" :disabled="page <= 1" @click="goToPage(page - 1)">
          <ChevronLeft :size="16" />上一页
        </VBtn>
        <span>{{ page }} / {{ Math.ceil(total / PAGE_SIZE) }}</span>
        <VBtn type="button" :disabled="page * PAGE_SIZE >= total" @click="goToPage(page + 1)">
          下一页<ChevronRight :size="16" />
        </VBtn>
      </div>
    </div>
  </ModulePageShell>
</template>
<style scoped>
.list-filters,
.sort,
.title-line,
.address,
.frequency,
.toggle,
footer,
.meta,
.actions {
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
.task-card.expanded {
  border-color: color-mix(in srgb, var(--sw-plot) 45%, var(--sw-border));
}
.expanded .arrow {
  transform: rotate(180deg);
}
.task-main {
  display: grid;
  grid-template-columns: minmax(0, 1.4fr) minmax(260px, 1fr) auto;
  align-items: center;
  gap: 20px;
  padding: 13px 20px 11px;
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
  display: flex;
  flex-wrap: wrap;
  gap: 2px 6px;
  overflow-wrap: anywhere;
  margin-top: 7px;
  font-variant-numeric: tabular-nums;
}
.toggle {
  font-size: 13px;
  white-space: nowrap;
  color: var(--sw-muted);
}
footer {
  padding: 7px 14px 7px 20px;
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
.actions .v-btn {
  min-width: 0;
  padding-inline: 8px;
  height: 32px;
}
.actions .v-btn--variant-text:not(.v-btn--icon, .text-primary) {
  color: var(--sw-muted);
}
.actions .v-btn--icon {
  width: 32px;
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
  .actions .v-btn {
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
  .actions .v-btn {
    padding: 0 4px;
    height: 36px;
  }
  .actions :deep(.share-task) {
    min-width: 30px;
    width: 30px;
    height: 36px;
    padding: 0;
  }
  .actions :deep(.share-text),
  .actions .arrow,
  .actions .expand .prefix {
    display: none;
  }
  .meta {
    gap: 6px;
  }
  .meta span + span {
    padding-left: 6px;
  }
}
@container (max-width:400px) {
  .actions .v-btn:not(.v-btn--icon, .share-task) {
    flex: 1;
  }
  .actions .v-btn:not(.v-btn--icon, .share-task) svg {
    display: none;
  }
}
@media (max-width: 560px) {
  .finder {
    flex-basis: 100%;
    max-width: none;
  }
}
</style>
