<script setup lang="ts">
import { LogIn, Star } from '@lucide/vue'
import { onMounted, onUnmounted } from 'vue'
import { RouterView } from 'vue-router'
import ConfirmDialog from '@/components/shell/ConfirmDialog.vue'
import IconRail from '@/components/shell/IconRail.vue'
import MobileDrawer from '@/components/shell/MobileDrawer.vue'
import SubMenu from '@/components/shell/SubMenu.vue'
import TopBar from '@/components/shell/TopBar.vue'
import { LIST_POLL_MS } from '@/lib/constants'
import { useAuthStore } from '@/stores/auth'
import { useCatalogStore } from '@/stores/catalog'
import { useUiStore } from '@/stores/ui'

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
  <div v-if="!auth.ready" class="shell" style="align-items: center; justify-content: center">
    <p class="hint">正在加载星哨…</p>
  </div>
  <div
    v-else-if="auth.needsLogin"
    class="shell"
    style="align-items: center; justify-content: center; padding: 24px"
  >
    <section class="panel" style="max-width: 420px; width: 100%; text-align: center; padding: 32px">
      <div
        class="brand-mark"
        style="width: 44px; height: 44px; margin: 0 auto 14px; border-radius: 12px"
      >
        <Star :size="22" />
      </div>
      <h1 style="margin: 0 0 8px; font-size: 20px">星哨 StarWatch</h1>
      <p class="hint" style="margin: 0 0 20px">
        请使用星梦启航账号登录以管理你的定时监控任务与运行记录。
      </p>
      <p v-if="auth.error" class="flash" style="margin-bottom: 16px">{{ auth.error }}</p>
      <button
        class="btn primary"
        type="button"
        style="width: 100%; justify-content: center"
        :disabled="!auth.oauthConfigured"
        @click="auth.login()"
      >
        <LogIn :size="16" />
        {{ auth.oauthConfigured ? '使用星梦启航账号登录' : '尚未配置星梦 OAuth' }}
      </button>
    </section>
  </div>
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
