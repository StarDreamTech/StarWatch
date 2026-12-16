<script setup lang="ts">
import { Bell, Menu, Search } from '@lucide/vue'
import { nextTick, ref, watch } from 'vue'
import { VAutocomplete } from 'vuetify/components/VAutocomplete'
import { VBtn } from 'vuetify/components/VBtn'
import { VList, VListItem } from 'vuetify/components/VList'
import { VMenu } from 'vuetify/components/VMenu'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import BrandLogo from '@/components/common/BrandLogo.vue'
import { api, withQuery } from '@/lib/client'
import { BELL_LIMIT, SEARCH_DEBOUNCE_MS, SEARCH_LIMIT, taskDetailPath } from '@/lib/constants'
import { formatDateTime } from '@/lib/format'
import { useCatalogStore } from '@/stores/catalog'
import { useUiStore } from '@/stores/ui'
import type { Notification, Page, Task } from '@/types/api'

const route = useRoute()
const router = useRouter()
const ui = useUiStore()
const catalog = useCatalogStore()
const query = ref('')
const results = ref<Task[]>([])
const notices = ref<Notification[]>([])
const searching = ref(false)
watch(query, (value, _, cleanup) => {
  const text = value.trim()
  results.value = []
  searching.value = !!text
  if (!text) return

  let active = true
  const timer = window.setTimeout(async () => {
    try {
      const page = await api<Page<Task>>(withQuery('/tasks', { q: text, limit: SEARCH_LIMIT }))
      if (active) results.value = page.items
    } catch {
      if (active) results.value = []
    } finally {
      if (active) searching.value = false
    }
  }, SEARCH_DEBOUNCE_MS)
  cleanup(() => {
    active = false
    window.clearTimeout(timer)
  })
})

async function loadNotices(open: boolean) {
  if (!open) return
  try {
    const page = await api<Page<Notification>>(
      withQuery('/notifications', { unread_only: true, limit: BELL_LIMIT }),
    )
    notices.value = page.items
  } catch {
    notices.value = []
  }
}

async function openNotice(item: Notification) {
  try {
    await api('/notifications/read', {
      method: 'POST',
      body: JSON.stringify({ ids: [item.id] }),
    })
    await catalog.refresh()
  } catch {
    /* 已读失败不阻断跳转。 */
  }
  if (!item.run_available) {
    ui.flash('关联日志未保存或已删除')
    return
  }
  await router.push(`/runs/${item.run_id}`)
}

async function openTask(task: Task | null) {
  if (!task) return
  // The autocomplete writes the selected title after emitting the model update.
  await nextTick()
  query.value = ''
  void router.push(taskDetailPath(task.task_type, task.id))
}
</script>

<template>
  <header class="topbar">
    <VBtn
      icon
      variant="text"
      size="small"
      class="mobile-only text-muted"
      type="button"
      aria-label="打开导航"
      @click="ui.drawerOpen = true"
    >
      <Menu :size="18" />
    </VBtn>
    <RouterLink class="brand" to="/" @click="ui.openModule()">
      <span class="brand-mark" aria-hidden="true"><BrandLogo :size="34" /></span>
      <span class="brand-copy">
        <span class="brand-name">星哨</span>
        <span class="brand-en">StarWatch</span>
      </span>
    </RouterLink>
    <nav class="crumbs desktop-only" aria-label="当前位置">
      <span v-for="(crumb, index) in route.meta.crumbs" :key="crumb">
        <span v-if="index"> / </span>
        <strong v-if="index === route.meta.crumbs.length - 1">{{ crumb }}</strong>
        <span v-else>{{ crumb }}</span>
      </span>
    </nav>
    <VAutocomplete
      v-model:search="query"
      class="ml-auto min-w-0 flex-1 md:max-w-[440px]"
      aria-label="搜索任务"
      placeholder="搜索任务名称或地址"
      rounded="pill"
      :prepend-inner-icon="Search"
      menu-icon=""
      :model-value="null"
      :loading="searching"
      :items="results"
      item-title="name"
      item-value="id"
      :item-props="(task: Task) => ({ subtitle: task.request.url })"
      :hide-no-data="!query.trim()"
      :no-data-text="searching ? '正在搜索…' : '没有匹配的任务'"
      no-filter
      return-object
      @update:model-value="openTask"
    />
    <VMenu
      location="bottom end"
      :offset="8"
      width="min(360px, 90vw)"
      content-class="sw-options"
      @update:model-value="loadNotices"
    >
      <template #activator="{ props }">
        <VBtn
          v-bind="props"
          icon
          variant="text"
          size="small"
          class="text-muted"
          aria-label="监控告警通知"
          title="监控告警通知"
        >
          <Bell :size="18" />
          <span v-if="catalog.stats && catalog.stats.unread_notifications > 0" class="badge-dot">
            {{
              catalog.stats.unread_notifications > 99 ? '99+' : catalog.stats.unread_notifications
            }}
          </span>
        </VBtn>
      </template>
      <VList density="compact">
        <VListItem v-if="!notices.length" class="text-muted" title="没有未读监控告警" />
        <VListItem
          v-for="item in notices"
          :key="item.id"
          :title="item.title"
          :subtitle="formatDateTime(item.created_at) + ' · ' + item.message"
          @click="openNotice(item)"
        />
        <VListItem to="/alerts" class="text-cyan" title="查看全部监控通知" />
      </VList>
    </VMenu>
  </header>
</template>
