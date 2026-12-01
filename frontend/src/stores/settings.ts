import { defineStore } from 'pinia'
import { reactive, ref, watch } from 'vue'
import { api } from '@/api/client'
import { models as seedModels } from '@/data/mock'
import type { ModelInfo } from '@/types'

export const useSettings = defineStore('settings', () => {
  const models = ref<ModelInfo[]>(structuredClone(seedModels))
  const defaultModel = ref('nexora-pro')
  const modelConfig = reactive({ temperature: 0.4, maxTokens: 8192, topP: 0.95, reasoning: 'medium', streaming: true, systemPrompt: 'You are Nexora, an autonomous agent. Be concise, cite sources, and ask before irreversible actions.' })

  const general = reactive({ name: 'Bashir', email: 'bashir@nexora.dev', language: 'English', timezone: 'Africa/Kigali (UTC+2)', density: 'comfortable', sendOnEnter: true, agentMode: true, sounds: false })

  const security = reactive({
    approvalDestructive: true,
    approvalExternal: true,
    sandboxNetwork: 'allowlist',
    twoFactor: true,
    secretRedaction: true,
    sessionTimeout: '7d',
  })

  const sitePermissions = ref([
    { domain: 'github.com', access: 'allow', login: true, downloads: true },
    { domain: '*.google.com', access: 'allow', login: true, downloads: false },
    { domain: 'deskly.io', access: 'allow', login: false, downloads: false },
    { domain: 'linkedin.com', access: 'ask', login: false, downloads: false },
    { domain: '*.bank.*', access: 'block', login: false, downloads: false },
  ])

  const browser = reactive({ headless: false, blockTrackers: true, autoDownload: false, cookies: 'session' })

  const modelName = (id: string) => models.value.find((m) => m.id === id)?.name ?? id

  /** Spending limits enforced by the agent runtime (USD; null = no limit). */
  const budget = reactive<{ monthlyUsd: number | null; perTaskUsd: number | null }>({ monthlyUsd: null, perTaskUsd: null })

  /** Memory: let the agent save durable facts it learns about you after each task. */
  const memorySettings = reactive({ autoLearn: true })

  /* ---- Backend sync: preferences persist server-side (the agent reads modelConfig, sitePermissions, budget). ---- */
  let syncing = false
  let saveTimer: number | undefined
  async function load() {
    try {
      const p = await api.get<Record<string, any>>('/preferences')
      syncing = true
      if (p.defaultModel) defaultModel.value = p.defaultModel
      if (p.modelConfig) Object.assign(modelConfig, p.modelConfig)
      if (p.general) Object.assign(general, p.general)
      if (p.security) Object.assign(security, p.security)
      if (p.browser) Object.assign(browser, p.browser)
      if (Array.isArray(p.sitePermissions)) sitePermissions.value = p.sitePermissions
      if (p.budget) Object.assign(budget, p.budget)
      if (p.memorySettings) Object.assign(memorySettings, p.memorySettings)
      const remote = await api.get<ModelInfo[]>('/models').catch(() => null)
      if (remote?.length) models.value = remote
    } catch {
      return
    } finally {
      setTimeout(() => (syncing = false))
    }
    watch(
      [defaultModel, modelConfig, general, security, browser, sitePermissions, budget, memorySettings],
      () => {
        if (syncing) return
        window.clearTimeout(saveTimer)
        saveTimer = window.setTimeout(() => {
          api
            .put('/preferences', { defaultModel: defaultModel.value, modelConfig, general, security, browser, sitePermissions: sitePermissions.value, budget, memorySettings })
            .catch(() => {})
        }, 600)
      },
      { deep: true },
    )
  }

  return { models, defaultModel, modelConfig, general, security, sitePermissions, browser, budget, memorySettings, modelName, load }
})
