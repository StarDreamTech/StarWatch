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

  const isAuthenticated = computed(() => user.value !== null)
  const isAdmin = computed(() => Boolean(user.value?.is_admin))
  const needsLogin = computed(() => ready.value && authEnabled.value && !user.value)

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
    try {
      user.value = await api<User>('/auth/me')
    } catch (err) {
      if (err instanceof ApiError && err.status === 403) {
        error.value = err.message
      }
      user.value = null
    } finally {
      ready.value = true
    }
  }

  function login(nextPath?: string) {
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
    login,
    logout,
  }
})
