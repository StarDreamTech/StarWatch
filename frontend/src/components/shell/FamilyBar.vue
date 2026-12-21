<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { bindAccountZone } from '@/lib/timezone'

onUnmounted(bindAccountZone())

const links = ref<HTMLElement>()
const ready = ref(false)

function mountNavigation() {
  const nav = (window as Window & { StarDreamNav?: { mount(el: HTMLElement): void } }).StarDreamNav
  if (!nav || !links.value) return
  nav.mount(links.value)
  ready.value = true
}

// Both shared scripts expect the navigation and the account slot to already exist.
onMounted(() => {
  mountNavigation()
  for (const path of ['nav/sdt-theme.js?v=family1', 'js/auth.js?v=36']) {
    const src = 'https://stardreamfly.com/' + path
    if (document.querySelector('script[src="' + src + '"]')) continue
    const script = document.createElement('script')
    script.async = false
    script.src = src
    if (path.startsWith('nav/')) script.onload = mountNavigation
    document.body.appendChild(script)
  }
})
</script>
<template>
  <div class="sdt-top-shell">
    <header class="sdt-bar">
      <nav
        v-show="ready"
        ref="links"
        class="sdt-links"
        data-sdt-managed
        aria-label="星梦产品矩阵"
      ></nav>
      <nav v-if="!ready" class="sdt-links-fallback" aria-label="星梦产品矩阵">
        <a href="https://stardreamfly.com/">星梦启航</a>
        <a data-sdt="watch" aria-current="page" href="/">星哨监控</a>
      </nav>
      <div class="nav-links sdt-tools">
        <button
          id="theme-btn"
          type="button"
          class="sky-toggle"
          aria-label="切换深色/浅色主题"
          title="切换白昼/星空主题"
        >
          <span class="sky-clouds"></span>
          <span class="sky-stars"><i></i><i></i><i></i><i></i><i></i></span>
          <span class="sky-orb"></span>
        </button>
      </div>
    </header>
  </div>
</template>

<style scoped>
.sdt-links-fallback {
  display: flex;
  gap: 1rem;
}
</style>
