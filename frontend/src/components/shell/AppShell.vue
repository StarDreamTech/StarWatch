<script setup lang="ts">
import { Star } from '@lucide/vue'
import { onMounted, onUnmounted } from 'vue'
import { RouterView, useRoute } from 'vue-router'
import ConfirmDialog from '@/components/shell/ConfirmDialog.vue'
import IconRail from '@/components/shell/IconRail.vue'
import MobileDrawer from '@/components/shell/MobileDrawer.vue'
import SubMenu from '@/components/shell/SubMenu.vue'
import TopBar from '@/components/shell/TopBar.vue'
import { LIST_POLL_MS } from '@/lib/constants'
import { useAuthStore } from '@/stores/auth'
import { useCatalogStore } from '@/stores/catalog'
import { useUiStore } from '@/stores/ui'
import LandingView from '@/views/LandingView.vue'

const route = useRoute()
const ui = useUiStore()
const catalog = useCatalogStore()
const auth = useAuthStore()
let timer = 0

function onKey(event: KeyboardEvent) {
  if (event.key !== 'Escape') return
  ui.drawerOpen = false
  ui.closePopovers()
  if (ui.pendingConfirm) ui.settleConfirm(false)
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
      <Star :size="22" />
    </div>
    <p class="hint">正在同步星哨轨道遥测…</p>
  </div>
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
  width: 48px;
  height: 48px;
  border-radius: 14px;
  background: linear-gradient(135deg, #06b6d4, #3b82f6, #8b5cf6);
  color: #fff;
  box-shadow: 0 0 28px rgb(6 182 212 / 55%);
  animation: boot-pulse 1.5s ease-in-out infinite;
}

@keyframes boot-pulse {
  50% {
    transform: scale(1.08);
    box-shadow: 0 0 40px rgb(34 211 238 / 80%);
  }
}
</style>
