import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api, subscribe } from '@/api/client'
import type { NotificationItem, Task } from '@/types'
import { useTasks } from './tasks'
import { useUi } from './ui'

interface Health {
  status: string
  provider: string
  llm: { configured: boolean; model: string | null }
}

/**
 * Detects the Python backend at startup. When reachable, stores switch from the
 * built-in offline simulation to live data (REST + SSE). When not — e.g. a static
 * deploy of the frontend only — the app keeps working on mock data.
 */
export const useBackend = defineStore('backend', () => {
  const online = ref(false)
  const checked = ref(false)
  const health = ref<Health | null>(null)
  let unsubscribe: (() => void) | undefined

  async function connect() {
    try {
      health.value = await api.get<Health>('/health', 2500)
      online.value = health.value.status === 'ok'
    } catch {
      online.value = false
    }
    checked.value = true
    if (!online.value) return false

    const tasks = useTasks()
    const ui = useUi()
    const [taskList, notes] = await Promise.all([api.get<Task[]>('/tasks'), api.get<NotificationItem[]>('/notifications')])
    tasks.replaceAll(taskList)
    ui.notifications = notes
    unsubscribe?.()
    unsubscribe = subscribe('/events', {
      task: (t: Task) => tasks.upsert(t),
      notification: (n: NotificationItem) => {
        ui.notifications.unshift(n)
        if (n.kind === 'approval') ui.toast(n.body, 'info')
      },
    })
    return true
  }

  return { online, checked, health, connect }
})
