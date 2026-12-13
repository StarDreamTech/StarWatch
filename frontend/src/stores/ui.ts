import { defineStore } from 'pinia'
import { ref } from 'vue'
import { NOTICE_MS } from '@/lib/constants'

export type ThemeName = 'light' | 'dark'

const SDT_THEME_KEY = 'sdt-theme'

export interface ConfirmRequest {
  title: string
  message: string
  confirmLabel: string
  tone: 'danger' | 'primary'
}

interface PendingConfirm extends ConfirmRequest {
  resolve: (accepted: boolean) => void
}

function readCookieTheme(): ThemeName | null {
  const match = document.cookie.match(/(?:^|; )sdt-theme=(light|dark)/)
  return match ? (match[1] as ThemeName) : null
}

function resolveInitialTheme(): ThemeName {
  const fromCookie = readCookieTheme()
  if (fromCookie) return fromCookie
  try {
    const saved = localStorage.getItem(SDT_THEME_KEY) || localStorage.getItem('starwatch.theme')
    if (saved === 'light' || saved === 'dark') return saved
  } catch {
    /* ignore */
  }
  const attr = document.documentElement.getAttribute('data-theme')
  if (attr === 'light' || attr === 'dark') return attr
  return window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark'
}

function fixSdtCurrentNav() {
  const startLink = document.querySelector('.sdt-links a[data-sdt="start"]')
  const watchLink = document.querySelector('.sdt-links a[data-sdt="watch"]')
  if (watchLink) {
    startLink?.classList.remove('is-current')
    startLink?.removeAttribute('aria-current')
    watchLink.classList.add('is-current')
    watchLink.setAttribute('aria-current', 'page')
  }
}

export const useUiStore = defineStore('ui', () => {
  const theme = ref<ThemeName>('dark')
  const drawerOpen = ref(false)
  const submenuCollapsed = ref(false)
  const notice = ref<string | null>(null)
  const searchOpen = ref(false)
  const bellOpen = ref(false)
  const menuOpen = ref(false)
  const pendingConfirm = ref<PendingConfirm | null>(null)
  let listenersBound = false

  function applyTheme(next: ThemeName, persistCookie = true) {
    theme.value = next
    document.documentElement.setAttribute('data-theme', next)
    document.documentElement.classList.toggle('dark', next === 'dark')
    const btn = document.getElementById('theme-btn')
    if (btn) btn.setAttribute('aria-pressed', next === 'dark' ? 'true' : 'false')
    try {
      localStorage.setItem(SDT_THEME_KEY, next)
    } catch {
      /* ignore */
    }
    if (persistCookie && window.location.hostname.endsWith('stardreamfly.com')) {
      document.cookie = `sdt-theme=${next}; Domain=.stardreamfly.com; Path=/; Max-Age=31536000; SameSite=Lax; Secure`
    }
  }

  function syncFromExternal() {
    const cookieTheme = readCookieTheme()
    if (cookieTheme && cookieTheme !== theme.value) {
      applyTheme(cookieTheme, false)
    }
    fixSdtCurrentNav()
  }

  function hydrateTheme() {
    applyTheme(resolveInitialTheme(), true)
    fixSdtCurrentNav()
    window.setTimeout(fixSdtCurrentNav, 120)
    window.setTimeout(fixSdtCurrentNav, 600)
    if (listenersBound) return
    listenersBound = true

    // 监听顶栏 .sky-toggle (sdt-theme.js) 派发的主题变更事件
    document.addEventListener('sdt:theme', (event: Event) => {
      const detail = (event as CustomEvent<string>).detail
      if (detail === 'light' || detail === 'dark') {
        applyTheme(detail, false)
      }
    })

    // 从主站 stardreamfly.com 切回星哨标签页时，零刷新同步 .stardreamfly.com 的 sdt-theme Cookie
    window.addEventListener('focus', syncFromExternal)
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible') syncFromExternal()
    })
    window.addEventListener('storage', (event: StorageEvent) => {
      if (event.key === SDT_THEME_KEY && (event.newValue === 'light' || event.newValue === 'dark')) {
        applyTheme(event.newValue, false)
      }
    })
  }

  function toggleTheme() {
    applyTheme(theme.value === 'dark' ? 'light' : 'dark', true)
  }

  function openModule() {
    submenuCollapsed.value = false
    drawerOpen.value = false
  }

  function closePopovers() {
    searchOpen.value = false
    bellOpen.value = false
    menuOpen.value = false
  }

  function flash(message: string) {
    notice.value = message
    window.setTimeout(() => {
      if (notice.value === message) notice.value = null
    }, NOTICE_MS)
  }

  function confirm(request: ConfirmRequest): Promise<boolean> {
    return new Promise((resolve) => {
      pendingConfirm.value = { ...request, resolve }
    })
  }

  function settleConfirm(accepted: boolean) {
    pendingConfirm.value?.resolve(accepted)
    pendingConfirm.value = null
  }

  return {
    theme,
    drawerOpen,
    submenuCollapsed,
    notice,
    searchOpen,
    bellOpen,
    menuOpen,
    pendingConfirm,
    applyTheme,
    hydrateTheme,
    toggleTheme,
    openModule,
    closePopovers,
    flash,
    confirm,
    settleConfirm,
  }
})
