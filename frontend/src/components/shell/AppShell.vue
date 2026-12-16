<script setup lang="ts">
import { defineAsyncComponent, onMounted, onUnmounted } from 'vue'
import { RouterView, useRoute } from 'vue-router'
import BrandLogo from '@/components/common/BrandLogo.vue'
import ConfirmDialog from '@/components/shell/ConfirmDialog.vue'
import IconRail from '@/components/shell/IconRail.vue'
import MobileDrawer from '@/components/shell/MobileDrawer.vue'
import SubMenu from '@/components/shell/SubMenu.vue'
import TopBar from '@/components/shell/TopBar.vue'
import { LIST_POLL_MS } from '@/lib/constants'
import { useAuthStore } from '@/stores/auth'
import { useCatalogStore } from '@/stores/catalog'
import { useUiStore } from '@/stores/ui'

const LandingView = defineAsyncComponent(() => import('@/views/LandingView.vue'))

const route = useRoute()
const ui = useUiStore()
const catalog = useCatalogStore()
const auth = useAuthStore()
let timer = 0

function onKey(event: KeyboardEvent) {
  if (event.key !== 'Escape') return
  ui.drawerOpen = false
}

onMounted(async () => {
  window.addEventListener('keydown', onKey)
  await auth.init()
  if (!auth.needsLogin) {
    void catalog.refresh()
    timer = window.setInterval(() => {
      if (!auth.needsLogin) void catalog.refresh()
    }, LIST_POLL_MS)
  }
})

onUnmounted(() => {
  window.clearInterval(timer)
  window.removeEventListener('keydown', onKey)
})
</script>

<template>
  <div v-if="!auth.ready" class="sw-boot">
    <div class="sw-boot-mark">
      <BrandLogo :size="54" />
    </div>
    <p class="hint">正在同步星哨轨道遥测…</p>
  </div>
  <RouterView v-else-if="route.meta.publicView" :key="route.path" />
  <LandingView v-else-if="auth.needsLogin || route.meta.fullscreen" />
  <div v-else class="shell">
    <TopBar />
    <div class="shell-body">
      <IconRail class="desktop-only" />
      <SubMenu class="desktop-only" />
      <main class="content">
        <p v-if="ui.notice" class="flash" role="status">{{ ui.notice }}</p>
        <RouterView />
      </main>
    </div>
    <MobileDrawer />
    <ConfirmDialog />
  </div>
</template>

<style scoped>
.sw-boot {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 14px;
  flex: 1;
  min-height: calc(100dvh - 53px);
  background: var(--sw-canvas);
  color: var(--sw-ink);
}

.sw-boot-mark {
  display: grid;
  place-items: center;
  filter: drop-shadow(0 6px 22px rgb(6 182 212 / 42%));
}
</style>
