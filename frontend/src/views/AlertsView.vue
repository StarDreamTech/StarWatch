<script setup lang="ts">
import DataTablePager from '@/components/common/data-table/DataTablePager.vue'
import { VBtn } from 'vuetify/components/VBtn'
import { VCheckboxBtn } from 'vuetify/components/VCheckbox'
import { Bell } from '@lucide/vue'
import { onMounted, ref } from 'vue'
import EmptyState from '@/components/common/EmptyState.vue'
import LoadingSkeleton from '@/components/common/LoadingSkeleton.vue'
import ModulePageShell from '@/components/common/ModulePageShell.vue'
import OutcomeBadge from '@/components/common/OutcomeBadge.vue'
import { ApiError, api, withQuery } from '@/lib/client'
import { CATEGORY_LABEL, DELIVERY_LABEL, PAGE_SIZE } from '@/lib/constants'
import { formatDateTime } from '@/lib/format'
import { moduleById } from '@/lib/navigation'
import { useCatalogStore } from '@/stores/catalog'
import { useUiStore } from '@/stores/ui'
import type { Notification, Page } from '@/types/api'

const catalog = useCatalogStore()
const ui = useUiStore()
const items = ref<Notification[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(PAGE_SIZE)
const unreadOnly = ref(false)
const loading = ref(true)
const error = ref('')
const current = moduleById('alerts')

let request = 0
async function load(): Promise<void> {
  const version = ++request
  error.value = ''
  try {
    const result = await api<Page<Notification>>(
      withQuery('/notifications', {
        unread_only: unreadOnly.value || undefined,
        limit: pageSize.value,
        offset: (page.value - 1) * pageSize.value,
      }),
    )
    if (version !== request) return
    const last = Math.max(1, Math.ceil(result.total / pageSize.value))
    if (page.value > last) {
      page.value = last
      return load()
    }
    items.value = result.items
    total.value = result.total
    await catalog.refresh()
  } catch (caught) {
    if (version !== request) return
    error.value = caught instanceof ApiError ? caught.message : '通知加载失败'
  } finally {
    if (version === request) loading.value = false
  }
}

function showUnreadOnly() {
  page.value = 1
  void load()
}

function goToPage(next: number, size: number) {
  pageSize.value = size
  page.value = next
  void load()
}

async function mark(ids: string[] | null) {
  try {
    await api('/notifications/read', { method: 'POST', body: JSON.stringify({ ids }) })
    ui.flash(ids ? '已标为已读' : '全部未读已处理')
    await load()
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught.message : '标记已读失败'
  }
}

onMounted(() => void load())
</script>

<template>
  <ModulePageShell
    :title="current.name"
    :description="$route.meta.description"
    :icon="current.icon"
    :accent="current.accent"
  >
    <template #actions>
      <VBtn type="button" @click="mark(null)">全部标为已读</VBtn>
    </template>
    <div class="toolbar">
      <VCheckboxBtn v-model="unreadOnly" label="只看未读" @update:model-value="showUnreadOnly" />
    </div>
    <p v-if="error" class="banner banner-danger" role="alert">{{ error }}</p>
    <LoadingSkeleton v-if="loading" />
    <EmptyState
      v-else-if="items.length === 0"
      title="没有通知"
      description="变化、失败和拦截产生后会出现在这里。"
      :icon="Bell"
      accent="rose"
    />
    <div v-else class="stack">
      <article
        v-for="item in items"
        :key="item.id"
        class="card form-card"
        :style="item.read ? undefined : { borderColor: 'var(--sw-rose)' }"
      >
        <div class="toolbar">
          <strong>{{ item.title }}</strong>
          <OutcomeBadge :outcome="item.outcome" />
          <span class="badge" data-tone="rose">{{ CATEGORY_LABEL[item.category] }}</span>
          <span class="badge" data-tone="muted">{{ DELIVERY_LABEL[item.delivery] }}</span>
        </div>
        <p>{{ item.message }}</p>
        <p class="hint">
          {{ item.task_name }} · {{ formatDateTime(item.created_at) }} · {{ item.provider
          }}<span v-if="item.delivery_detail"> · {{ item.delivery_detail }}</span>
        </p>
        <div class="row-actions">
          <VBtn v-if="item.run_available" :to="`/runs/${item.run_id}`">查看运行</VBtn>
          <span v-else class="hint">关联日志未保存或已删除</span>
          <VBtn v-if="!item.read" type="button" @click="mark([item.id])"> 标为已读 </VBtn>
        </div>
      </article>
      <DataTablePager
        :total="total"
        :page="page"
        :page-size="pageSize"
        :loading="loading"
        @change="goToPage"
      />
    </div>
  </ModulePageShell>
</template>
