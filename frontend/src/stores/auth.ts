import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { ApiError, api } from '@/lib/client'
import type { AuthConfig, User } from '@/types/api'

export const useAuthStore = defineStore('auth', () => {
  const ready = ref(false)
  const authEnabled = ref(false)
  const oauthConfigured = ref(false)
  const loginUrl = ref('/api/auth/login')
  const user = ref<User | null>(null)
  const error = ref('')
  let syncBound = false

  const isAuthenticated = computed(() => user.value !== null)
  const isAdmin = computed(() => Boolean(user.value?.is_admin))
  const needsLogin = computed(() => ready.value && authEnabled.value && !user.value)

  async function refreshMe() {
    try {
      user.value = await api<User>('/auth/me')
      error.value = ''
    } catch (err) {
      if (err instanceof ApiError && err.status === 403) {
        error.value = err.message
      }
      user.value = null
    }
  }

  function bindSdtAuthObserver() {
    if (syncBound) return
    syncBound = true

    // 当从主站或其他子站登录/退出后切回本页，自动刷新会话状态
    window.addEventListener('focus', () => void refreshMe())
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible') void refreshMe()
    })

    // 观察顶栏 auth.js (.nav-auth-btn) 的渲染变化，用户在顶栏弹窗登录/退出后即时同步星哨状态
    const attach = () => {
      const tools = document.querySelector('.sdt-tools')
      if (!tools) return
      let lastText = tools.textContent || ''
      const obs = new MutationObserver(() => {
        const nowText = tools.textContent || ''
        if (nowText !== lastText) {
          const wasSignInBtn = !lastText.includes('登录') && nowText.includes('登录')
          lastText = nowText
          if (wasSignInBtn && user.value) {
            void logout()
          } else {
            void refreshMe()
          }
        }
      })
      obs.observe(tools, { childList: true, subtree: true, characterData: true })
    }
    if (document.readyState === 'complete') attach()
    else window.addEventListener('load', attach, { once: true })
  }

  async function init() {
    error.value = ''
    try {
      const cfg = await api<AuthConfig>('/auth/config')
      authEnabled.value = cfg.auth_enabled
      oauthConfigured.value = cfg.oauth_configured
      loginUrl.value = cfg.login_url || '/api/auth/login'
    } catch {
      authEnabled.value = false
    }
    await refreshMe()
    ready.value = true
    bindSdtAuthObserver()
  }

  function login(nextPath?: string) {
    // 若在 *.stardreamfly.com 且顶栏统一 auth.js 登录按钮已挂载，优先直接唤起星梦原生登录框，免跳转
    const sdtBtn = document.querySelector<HTMLButtonElement>('.sdt-bar .nav-auth-btn')
    if (
      sdtBtn &&
      window.location.hostname.endsWith('stardreamfly.com') &&
      (sdtBtn.textContent || '').includes('登录')
    ) {
      sdtBtn.click()
      return
    }
    const target = nextPath ?? `${window.location.pathname}${window.location.search}`
    const query = new URLSearchParams({ next: target })
    window.location.href = `${loginUrl.value}?${query.toString()}`
  }

  async function logout() {
    try {
      await api('/auth/logout', { method: 'POST' })
    } finally {
      user.value = null
    }
  }

  return {
    ready,
    authEnabled,
    oauthConfigured,
    loginUrl,
    user,
    error,
    isAuthenticated,
    isAdmin,
    needsLogin,
    init,
    refreshMe,
    login,
    logout,
  }
})
