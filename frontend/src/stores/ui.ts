import { defineStore } from 'pinia'
import { ref, watch } from 'vue'
import { notifications as seedNotifications } from '@/data/mock'
import type { NotificationItem } from '@/types'

export type ThemePref = 'dark' | 'light' | 'system'

function resolveTheme(pref: ThemePref): 'dark' | 'light' {
  if (pref === 'system') return window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark'
  return pref
}

export const useUi = defineStore('ui', () => {
  const themePref = ref<ThemePref>((localStorage.getItem('nexora.theme') as ThemePref) || 'dark')
  const theme = ref<'dark' | 'light'>(resolveTheme(themePref.value))
  const sidebarCollapsed = ref(localStorage.getItem('nexora.sidebar') === 'collapsed')
  const mobileNavOpen = ref(false)
  const commandOpen = ref(false)
  const notificationsOpen = ref(false)
  const notifications = ref<NotificationItem[]>(structuredClone(seedNotifications))
  const toasts = ref<{ id: number; text: string; kind: 'success' | 'error' | 'info' }[]>([])

  function applyTheme() {
    theme.value = resolveTheme(themePref.value)
    document.documentElement.dataset.theme = theme.value
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', theme.value === 'dark' ? '#0E0F13' : '#F6F7F9')
  }
  watch(themePref, (v) => {
    localStorage.setItem('nexora.theme', v)
    applyTheme()
  })
  window.matchMedia('(prefers-color-scheme: light)').addEventListener('change', () => {
    if (themePref.value === 'system') applyTheme()
  })
  watch(sidebarCollapsed, (v) => localStorage.setItem('nexora.sidebar', v ? 'collapsed' : 'expanded'))

  function toggleTheme() {
    themePref.value = theme.value === 'dark' ? 'light' : 'dark'
  }

  let toastId = 0
  function toast(text: string, kind: 'success' | 'error' | 'info' = 'info') {
    const id = ++toastId
    toasts.value.push({ id, text, kind })
    setTimeout(() => (toasts.value = toasts.value.filter((t) => t.id !== id)), 3200)
  }

  function notify(n: Omit<NotificationItem, 'id' | 'read' | 'time'>) {
    notifications.value.unshift({ ...n, id: 'n' + Date.now(), read: false, time: 'now' })
  }

  return {
    themePref,
    theme,
    sidebarCollapsed,
    mobileNavOpen,
    commandOpen,
    notificationsOpen,
    notifications,
    toasts,
    toggleTheme,
    applyTheme,
    toast,
    notify,
  }
})
