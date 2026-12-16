<script setup lang="ts">
import { onMounted, onUnmounted } from 'vue'
import { bindAccountZone } from '@/lib/timezone'

onUnmounted(bindAccountZone())

// Both shared scripts expect the navigation and the account slot to already exist.
onMounted(() => {
  for (const path of ['nav/sdt-theme.js?v=20261214', 'js/auth.js?v=28']) {
    const src = 'https://stardreamfly.com/' + path
    if (document.querySelector('script[src="' + src + '"]')) continue
    const script = document.createElement('script')
    script.async = false
    script.src = src
    if (path.startsWith('nav/'))
      script.onload = () => {
        const start = document.querySelector('a[data-sdt="start"]')
        start?.classList.remove('is-current')
        start?.removeAttribute('aria-current')
      }
    document.body.appendChild(script)
  }
})
</script>
<template>
  <div class="sdt-top-shell">
    <header class="sdt-bar">
      <nav class="sdt-links" aria-label="星梦产品矩阵">
        <a data-sdt="start" href="https://stardreamfly.com/">星梦启航</a>
        <a data-sdt="ai" href="https://ai.stardreamfly.com/">星门 AI</a>
        <a data-sdt="blog" href="https://stardreamfly.com/blog/">技术博客</a>
        <a data-sdt="learn" href="https://learnspider.stardreamfly.com/">爬虫百战成神</a>
        <a data-sdt="lock" href="https://lock.stardreamfly.com/">星锁 Cloud</a>
        <a data-sdt="watch" class="is-current" aria-current="page" href="/">
          <span class="sdt-nav-ico" aria-hidden="true" style="color: #22d3ee">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="1.8"
              stroke-linecap="round"
              stroke-linejoin="round"
            >
              <circle cx="12" cy="12" r="9" />
              <path
                d="M12 8c.6 2.3 1.7 3.4 4 4-2.3.6-3.4 1.7-4 4-.6-2.3-1.7-3.4-4-4 2.3-.6 3.4-1.7 4-4Z"
                fill="currentColor"
                stroke="none"
              />
              <path d="M12 12l6.2-6.2" />
              <circle cx="16.2" cy="7.8" r="1.45" fill="#34d399" stroke="none" />
            </svg>
          </span>
          星哨监控
        </a>
        <a data-sdt="tech" href="https://tech.stardreamfly.com/">星梦科技</a>
        <a data-sdt="more" href="https://stardreamfly.com/more/support">+更多</a>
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
