<script setup lang="ts">
import DataTablePager from '@/components/common/data-table/DataTablePager.vue'
import { VTextField } from 'vuetify/components/VTextField'
import { VBtn } from 'vuetify/components/VBtn'
import {
  Activity,
  AlertTriangle,
  Layers,
  RefreshCw,
  Search,
  ShieldCheck,
  ShieldOff,
  UserCheck,
  Users,
  UserX,
} from '@lucide/vue'
import { displayZone } from '@/lib/timezone'
import { onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import UserAvatar from '@/components/common/UserAvatar.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import LoadingSkeleton from '@/components/common/LoadingSkeleton.vue'
import ModulePageShell from '@/components/common/ModulePageShell.vue'
import OutcomeBadge from '@/components/common/OutcomeBadge.vue'
import StatCard from '@/components/common/StatCard.vue'
import { ApiError, api, withQuery } from '@/lib/client'
import { TASK_TYPE_LABEL } from '@/lib/constants'
import { formatDateTime, formatLatency } from '@/lib/format'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import type { AdminOverview, AdminUserSummary, Page, RunSummary, Task, User } from '@/types/api'

const auth = useAuthStore()
const ui = useUiStore()

const loading = ref(true)
const error = ref('')
const overview = ref<AdminOverview | null>(null)
const users = ref<AdminUserSummary[]>([])
const totalUsers = ref(0)
const query = ref('')

const selected = ref<AdminUserSummary | null>(null)
const userTasks = ref<Task[]>([])
const userRuns = ref<RunSummary[]>([])
const detailLoading = ref(false)
const busyUserId = ref('')
let loadVersion = 0
let detailVersion = 0
function initial() {
  return { page: 1, size: 20, total: 0 }
}
const usersPage = ref(initial())
const tasks = ref(initial())
const runs = ref(initial())
const appliedQuery = ref('')
function slice({ page, size }: ReturnType<typeof initial>) {
  return { limit: size, offset: (page - 1) * size }
}
function search() {
  appliedQuery.value = query.value.trim()
  usersPage.value.page = 1
  void loadAll()
}
function turn(target: ReturnType<typeof initial>, page: number, size: number) {
  Object.assign(target, { page, size })
  if (target === usersPage.value) void loadAll()
  else if (selected.value) void inspectUser(selected.value)
}

async function loadAll() {
  const version = ++loadVersion
  loading.value = true
  error.value = ''
  try {
    const [ov, page] = await Promise.all([
      api<AdminOverview>(withQuery('/admin/overview', { timezone: displayZone.value })),
      api<Page<AdminUserSummary>>(
        withQuery('/admin/users', {
          q: appliedQuery.value || undefined,
          ...slice(usersPage.value),
        }),
      ),
    ])
    if (version !== loadVersion) return
    overview.value = ov
    const last = Math.max(1, Math.ceil(page.total / usersPage.value.size))
    if (usersPage.value.page > last) {
      usersPage.value.page = last
      void loadAll()
      return
    }
    users.value = page.items
    totalUsers.value = page.total
  } catch (err) {
    if (version !== loadVersion) return
    error.value = err instanceof ApiError ? err.message : '加载管理后台数据失败'
  } finally {
    if (version === loadVersion) loading.value = false
  }
}

async function inspectUser(row: AdminUserSummary) {
  const version = ++detailVersion
  if (selected.value?.user.id !== row.user.id) {
    tasks.value = initial()
    runs.value = initial()
    userTasks.value = []
    userRuns.value = []
  }
  selected.value = row
  detailLoading.value = true
  try {
    const [tasksPage, runsPage] = await Promise.all([
      api<Page<Task>>(withQuery('/admin/tasks', { owner_id: row.user.id, ...slice(tasks.value) })),
      api<Page<RunSummary>>(
        withQuery('/admin/runs', { owner_id: row.user.id, ...slice(runs.value) }),
      ),
    ])
    if (version !== detailVersion) return
    tasks.value.total = tasksPage.total
    runs.value.total = runsPage.total
    const retry = [tasks.value, runs.value].some((p) => {
      const last = Math.max(1, Math.ceil(p.total / p.size))
      if (p.page <= last) return false
      p.page = last
      return true
    })
    if (retry) {
      void inspectUser(row)
      return
    }
    userTasks.value = tasksPage.items
    userRuns.value = runsPage.items
  } catch (err) {
    if (version === detailVersion)
      ui.flash(err instanceof ApiError ? err.message : '读取用户详情失败')
  } finally {
    if (version === detailVersion) detailLoading.value = false
  }
}

async function toggleAdmin(row: AdminUserSummary) {
  busyUserId.value = row.user.id
  try {
    const updated = await api<User>(`/admin/users/${encodeURIComponent(row.user.id)}`, {
      method: 'PATCH',
      body: JSON.stringify({ is_admin: !row.user.is_admin }),
    })
    row.user = updated
    ui.flash(
      updated.is_admin
        ? `已将 ${updated.nickname} 设为管理员`
        : `已取消 ${updated.nickname} 的管理员权限`,
    )
    await loadAll()
  } catch (err) {
    ui.flash(err instanceof ApiError ? err.message : '更新权限失败')
  } finally {
    busyUserId.value = ''
  }
}

async function toggleDisabled(row: AdminUserSummary) {
  busyUserId.value = row.user.id
  try {
    const updated = await api<User>(`/admin/users/${encodeURIComponent(row.user.id)}`, {
      method: 'PATCH',
      body: JSON.stringify({ disabled: !row.user.disabled }),
    })
    row.user = updated
    ui.flash(updated.disabled ? `已禁用 ${updated.nickname}` : `已恢复 ${updated.nickname}`)
    await loadAll()
  } catch (err) {
    ui.flash(err instanceof ApiError ? err.message : '更新状态失败')
  } finally {
    busyUserId.value = ''
  }
}

watch(displayZone, loadAll)
onMounted(() => void loadAll())
</script>

<template>
  <ModulePageShell
    title="管理后台"
    description="查看星梦用户列表、任务分布、运行记录以及账号权限。"
    :icon="ShieldCheck"
    accent="rose"
  >
    <template #actions>
      <VBtn type="button" :disabled="loading" @click="loadAll">
        <RefreshCw :size="15" />
        刷新
      </VBtn>
    </template>

    <LoadingSkeleton v-if="loading && !overview" />
    <EmptyState
      v-else-if="error"
      title="无法加载管理后台"
      :description="error"
      :icon="ShieldOff"
      accent="rose"
    />
    <template v-else-if="overview">
      <section class="stats-grid">
        <StatCard
          label="注册用户"
          :value="overview.total_users"
          :hint="`活跃 ${overview.active_users} · 管理员 ${overview.admin_users} · 禁用 ${overview.disabled_users}`"
          :icon="Users"
          accent="rose"
        />
        <StatCard
          label="全站任务"
          :value="overview.stats.tasks"
          :hint="`启用 ${overview.stats.enabled}（网页 ${overview.stats.page_change} / 接口 ${overview.stats.api_check} / 压测 ${overview.stats.load_test}）`"
          :icon="Layers"
          accent="blue"
        />
        <StatCard
          label="今日运行"
          :value="overview.stats.runs_today"
          :hint="`内容变化 ${overview.stats.changed_today}`"
          :icon="Activity"
          accent="emerald"
        />
        <StatCard
          label="今日异常"
          :value="overview.stats.problems_today"
          :hint="`未读告警 ${overview.stats.unread_notifications}`"
          :icon="AlertTriangle"
          accent="amber"
        />
      </section>

      <section class="card form-card">
        <div
          style="
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 10px;
          "
        >
          <h2 style="margin: 0; font-size: 15px">用户列表（共 {{ totalUsers }} 人）</h2>
          <form style="display: flex; gap: 8px" @submit.prevent="search">
            <VTextField
              v-model="query"
              type="search"
              placeholder="搜索昵称 / handle / 邮箱 / sub"
              style="min-width: 240px"
            />
            <VBtn type="submit">
              <Search :size="14" />
              搜索
            </VBtn>
          </form>
        </div>

        <EmptyState
          v-if="users.length === 0"
          title="暂无用户记录"
          description="用户通过星梦 OAuth 登录后会出现在这里。"
          :icon="Users"
          accent="rose"
        />
        <div v-else class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>用户</th>
                <th>邮箱 / VIP</th>
                <th>任务（启用/总数）</th>
                <th>运行次数</th>
                <th>最近登录</th>
                <th>状态</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in users" :key="row.user.id">
                <td>
                  <UserAvatar :user="row.user" />
                  <strong>{{ row.user.nickname }}</strong>
                  <span
                    v-if="row.user.is_admin"
                    class="badge"
                    data-tone="rose"
                    style="margin-left: 6px"
                    >管理员</span
                  >
                  <div class="hint">@{{ row.user.handle || row.user.sub }}</div>
                </td>
                <td>
                  <div>{{ row.user.email || '—' }}</div>
                  <div class="hint">
                    <span v-if="row.user.is_vip" class="badge" data-tone="violet">{{
                      row.user.vip_tier
                    }}</span>
                    <span v-else>普通用户</span>
                  </div>
                </td>
                <td>{{ row.enabled_task_count }} / {{ row.task_count }}</td>
                <td>{{ row.run_count }}</td>
                <td>{{ formatDateTime(row.user.last_login_at) }}</td>
                <td>
                  <span class="badge" :data-tone="row.user.disabled ? 'rose' : 'emerald'">{{
                    row.user.disabled ? '已禁用' : '正常'
                  }}</span>
                </td>
                <td>
                  <div class="row-actions" style="flex-wrap: wrap">
                    <VBtn type="button" @click="inspectUser(row)"> 查看任务 </VBtn>
                    <VBtn
                      v-if="row.user.id !== auth.user?.id"
                      type="button"
                      :disabled="busyUserId === row.user.id"
                      @click="toggleAdmin(row)"
                    >
                      <ShieldOff v-if="row.user.is_admin" :size="14" />
                      <ShieldCheck v-else :size="14" />
                      {{ row.user.is_admin ? '取消管理' : '设为管理' }}
                    </VBtn>
                    <VBtn
                      v-if="row.user.id !== auth.user?.id"
                      type="button"
                      :disabled="busyUserId === row.user.id"
                      @click="toggleDisabled(row)"
                    >
                      <UserCheck v-if="row.user.disabled" :size="14" />
                      <UserX v-else :size="14" />
                      {{ row.user.disabled ? '恢复' : '禁用' }}
                    </VBtn>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <DataTablePager
          :page="usersPage.page"
          :page-size="usersPage.size"
          :total="totalUsers"
          @change="(p, n) => turn(usersPage, p, n)"
        />
      </section>

      <section v-if="selected" class="card form-card">
        <div
          style="
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 12px;
          "
        >
          <div>
            <UserAvatar :user="selected.user" />
            <h2 style="margin: 0; font-size: 15px">
              用户详情：{{ selected.user.nickname }}（@{{
                selected.user.handle || selected.user.sub
              }}）
            </h2>
            <p class="hint" style="margin: 4px 0 0">
              ID: {{ selected.user.id }} · 注册于 {{ formatDateTime(selected.user.created_at) }}
            </p>
          </div>
          <VBtn type="button" @click="selected = null">收起</VBtn>
        </div>

        <LoadingSkeleton v-if="detailLoading" />
        <div v-else style="display: grid; gap: 16px">
          <div>
            <h3 style="margin: 0 0 8px; font-size: 14px">该用户的监控任务</h3>
            <p v-if="userTasks.length === 0" class="hint">该用户还没有创建任务。</p>
            <div v-else class="table-wrap">
              <table class="table">
                <thead>
                  <tr>
                    <th>名称</th>
                    <th>类型</th>
                    <th>目标地址</th>
                    <th>状态</th>
                    <th>最近结果</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="task in userTasks" :key="task.id">
                    <td>{{ task.name }}</td>
                    <td>{{ TASK_TYPE_LABEL[task.task_type] }}</td>
                    <td style="max-width: 320px; overflow: hidden; text-overflow: ellipsis">
                      {{ task.request.url.split('?')[0] }}
                    </td>
                    <td>{{ task.enabled ? '启用' : '暂停' }}</td>
                    <td>
                      <OutcomeBadge v-if="task.last_outcome" :outcome="task.last_outcome" />
                      <span v-else class="hint">未运行</span>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            <DataTablePager
              :page="tasks.page"
              :page-size="tasks.size"
              :total="tasks.total"
              @change="(p, n) => turn(tasks, p, n)"
            />
          </div>

          <div>
            <h3 style="margin: 0 0 8px; font-size: 14px">该用户的运行记录</h3>
            <p v-if="userRuns.length === 0" class="hint">暂无运行记录。</p>
            <div v-else class="table-wrap">
              <table class="table">
                <thead>
                  <tr>
                    <th>任务</th>
                    <th>结果</th>
                    <th>状态码 / 耗时</th>
                    <th>摘要</th>
                    <th>开始时间</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="run in userRuns" :key="run.id">
                    <td>
                      <RouterLink :to="`/runs/${run.id}`">{{ run.task_name }}</RouterLink>
                    </td>
                    <td><OutcomeBadge :outcome="run.outcome" /></td>
                    <td>{{ run.status_code ?? '—' }} / {{ formatLatency(run.latency_ms) }}</td>
                    <td>{{ run.summary }}</td>
                    <td>{{ formatDateTime(run.started_at) }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <DataTablePager
              :page="runs.page"
              :page-size="runs.size"
              :total="runs.total"
              @change="(p, n) => turn(runs, p, n)"
            />
          </div>
        </div>
      </section>
    </template>
  </ModulePageShell>
</template>
