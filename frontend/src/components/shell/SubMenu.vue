<script setup lang="ts">
import { VBtn } from 'vuetify/components/VBtn'
import { PanelLeftClose } from '@lucide/vue'
import { computed } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { moduleById } from '@/lib/navigation'
import { useUiStore } from '@/stores/ui'

const route = useRoute()
const ui = useUiStore()
const current = computed(() => moduleById(route.meta.module))
</script>

<template>
  <aside
    v-if="current.children.length > 1"
    class="submenu"
    :class="{ collapsed: ui.submenuCollapsed }"
    :data-accent="current.accent"
  >
    <div class="submenu-inner">
      <VBtn
        class="mx-3 mb-2 justify-start text-muted"
        variant="text"
        type="button"
        @click="ui.submenuCollapsed = true"
      >
        <PanelLeftClose :size="16" />
        收起
      </VBtn>
      <RouterLink
        v-for="child in current.children"
        :key="child.to"
        :to="child.to"
        class="sub-link"
        :class="{ active: route.path === child.to }"
      >
        <component :is="child.icon" :size="16" />
        <span>
          {{ child.name }}
          <small>{{ child.description }}</small>
        </span>
      </RouterLink>
    </div>
  </aside>
</template>
