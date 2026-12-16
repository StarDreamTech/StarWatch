<script setup lang="ts">
import { computed, watch } from 'vue'
import { useDisplay } from 'vuetify'
import { VNavigationDrawer } from 'vuetify/components/VNavigationDrawer'
import { VBtn } from 'vuetify/components/VBtn'
import { X } from '@lucide/vue'
import { RouterLink, useRoute } from 'vue-router'
import { MODULES } from '@/lib/navigation'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

const route = useRoute()
const ui = useUiStore()
const { width } = useDisplay()
const mobile = computed(() => width.value < 768)
watch(mobile, (active) => {
  if (!active) ui.drawerOpen = false
})
const auth = useAuthStore()
const visibleModules = computed(() => MODULES.filter((item) => !item.adminOnly || auth.isAdmin))
</script>

<template>
  <VNavigationDrawer
    v-if="mobile"
    v-model="ui.drawerOpen"
    temporary
    touchless
    :width="Math.min(320, width * 0.86)"
  >
    <template #prepend>
      <div class="flex items-center justify-between border-b border-line px-4 py-2">
        <strong>星哨</strong>
        <VBtn icon size="small" variant="text" aria-label="关闭导航" @click="ui.drawerOpen = false">
          <X :size="18" />
        </VBtn>
      </div>
    </template>
    <nav class="px-2 pb-6" aria-label="移动导航">
      <section v-for="item in visibleModules" :key="item.id" :data-accent="item.accent">
        <h2 class="mx-3 mt-4 mb-1.5 text-[13px] text-muted">{{ item.name }}</h2>
        <RouterLink
          v-for="child in item.children"
          :key="child.to + item.id"
          :to="child.to"
          class="sub-link"
          :class="{ active: route.path === child.to }"
          @click="ui.drawerOpen = false"
        >
          <component :is="child.icon" :size="16" />
          <span>
            {{ child.name }}
            <small>{{ child.description }}</small>
          </span>
        </RouterLink>
      </section>
    </nav>
  </VNavigationDrawer>
</template>
