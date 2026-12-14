<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { fetchHealth } from '@/lib/client'
import { MODULES } from '@/lib/navigation'
import { useAuthStore } from '@/stores/auth'
import { useCatalogStore } from '@/stores/catalog'
import { useUiStore } from '@/stores/ui'
import type { Health } from '@/types/api'

const route = useRoute()
const ui = useUiStore()
const catalog = useCatalogStore()
const auth = useAuthStore()
const health = ref<Health | null>(null)

const visibleModules = computed(() => MODULES.filter((item) => !item.adminOnly || auth.isAdmin))

function select(id: string) {
  if (route.meta.module === id) ui.submenuCollapsed = false
  ui.openModule()
}

onMounted(async () => {
  try {
    health.value = await fetchHealth()
  } catch {
    health.value = null
  }
})
</script>

<template>
  <nav class="rail" aria-label="模块">
    <RouterLink
      v-for="item in visibleModules"
      :key="item.id"
      :to="item.to"
      class="rail-link"
      :class="{ active: route.meta.module === item.id }"
      :data-accent="item.accent"
      :title="item.name"
      @click="select(item.id)"
    >
      <component :is="item.icon" :size="18" />
      <span class="rail-copy">
        <span class="rail-name">{{ item.name }}</span>
        <span class="rail-en">{{ item.en }}</span>
      </span>
      <span v-if="catalog.count(item.id) > 0" class="count">{{ catalog.count(item.id) }}</span>
    </RouterLink>

    <div
      class="rail-status"
      :title="health?.mongo === 'ok' ? '调度器与 MongoDB 正常' : '调度器状态'"
    >
      <span class="rail-dot" :class="{ ok: health?.status === 'ok' }" />
      <span>{{ health?.status === 'ok' ? '引擎在线' : '连接检测中' }}</span>
    </div>
  </nav>
</template>

<style scoped>
.rail-status {
  margin: auto 10px 4px;
  padding: 7px 10px;
  border-radius: 8px;
  border: 1px solid var(--sw-border);
  background: color-mix(in srgb, var(--sw-panel) 70%, transparent);
  display: flex;
  align-items: center;
  gap: 7px;
  color: var(--sw-faint);
  font-size: 11.5px;
}

.rail-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--sw-amber);
}

.rail-dot.ok {
  background: var(--sw-emerald);
  box-shadow: 0 0 8px var(--sw-emerald);
}
</style>
